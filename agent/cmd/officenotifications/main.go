package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"math/rand/v2"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"os/user"
	"strings"
	"syscall"
	"time"

	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/api"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/config"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/notify"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/session"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/webhook"
)

func main() {
	configPath := flag.String("config", "", "внешний config.json только для отладки")
	once := flag.Bool("once", false, "тестовое уведомление без API")
	flag.Parse()

	var (
		cfg config.Config
		err error
	)
	if *configPath != "" {
		cfg, err = config.LoadFile(*configPath)
	} else {
		cfg, err = config.LoadEmbedded()
	}
	if err != nil {
		fatalf("конфиг: %v", err)
	}

	if err := notify.InitGUI(); err != nil {
		fatalf("gtk: %v", err)
	}

	if *once {
		runOnce()
		return
	}

	runDaemon(cfg)
}

func runOnce() {
	sender := notify.Sender{}
	closed := make(chan struct{})
	if err := sender.Show(notify.ShowParams{
		Title: "Тестовое уведомление",
		Body:  "Текст уведомления агента.\nЗакрывается только крестиком.",
		OnClosed: func() {
			close(closed)
			notify.QuitMainLoop()
		},
	}); err != nil {
		fatalf("уведомление: %v", err)
	}
	fmt.Println("тестовое уведомление отправлено, ожидаю закрытия...")
	notify.MainLoop()
	select {
	case <-closed:
	default:
	}
}

func runDaemon(cfg config.Config) {
	unlock, err := acquireInstanceLock()
	if err != nil {
		if errors.Is(err, errAlreadyRunning) {
			fmt.Println("агент уже запущен в этой сессии — повторный старт пропущен")
			return
		}
		fatalf("single-instance: %v", err)
	}
	defer unlock()

	client := api.New(cfg.APIBaseURL, cfg.AgentToken)
	sender := notify.Sender{}
	gate := &notify.Gate{}
	username := currentUsername()
	hostname, _ := os.Hostname()

	deliver := func(item api.DeliveryItem) error {
		ackNow, err := showItem(cfg, client, sender, gate, item)
		if err != nil {
			return err
		}
		if ackNow {
			go ackWithRetry(client, item.DeliveryID)
		}
		return nil
	}

	handler := webhook.NewNotifyHandler(cfg.AgentToken, deliver)
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	go listenWebhookWithRetry(ctx, cfg.ListenAddr(), handler)

	go func() {
		runDaemonLoop(ctx, cfg, client, deliver, username, hostname)
		notify.QuitMainLoop()
	}()

	fmt.Printf("agent started: webhook %s, api=%s\n", cfg.ListenAddr(), cfg.APIBaseURL)
	notify.MainLoop()
}

var errAlreadyRunning = errors.New("already running")

func isAddrInUse(err error) bool {
	if err == nil {
		return false
	}
	var opErr *net.OpError
	if errors.As(err, &opErr) {
		return isAddrInUse(opErr.Err)
	}
	var sysErr *os.SyscallError
	if errors.As(err, &sysErr) {
		return isAddrInUse(sysErr.Err)
	}
	// EADDRINUSE / WSAEADDRINUSE — через текст: константа syscall.EADDRINUSE есть не на всех GOOS.
	msg := strings.ToLower(err.Error())
	return strings.Contains(msg, "address already in use") ||
		strings.Contains(msg, "only one usage of each socket address")
}

// listenWebhookWithRetry поднимает приёмник; при занятом порте повторяет, не гася register.
func listenWebhookWithRetry(ctx context.Context, addr string, handler http.Handler) {
	backoff := time.Second
	for {
		if ctx.Err() != nil {
			return
		}
		err := webhook.ListenAndServe(addr, handler)
		if ctx.Err() != nil {
			return
		}
		if isAddrInUse(err) {
			fmt.Printf(
				"webhook %s занят (EADDRINUSE), повтор через %s. Проверьте: ss -lntp | grep %s; pgrep -a officenotifications\n",
				addr,
				backoff,
				addr,
			)
		} else {
			fmt.Printf("webhook server: %v; повтор через %s\n", err, backoff)
		}
		timer := time.NewTimer(backoff)
		select {
		case <-ctx.Done():
			timer.Stop()
			return
		case <-timer.C:
		}
		if backoff < 15*time.Second {
			backoff *= 2
			if backoff > 15*time.Second {
				backoff = 15 * time.Second
			}
		}
	}
}

func runDaemonLoop(
	ctx context.Context,
	cfg config.Config,
	client *api.Client,
	deliver func(api.DeliveryItem) error,
	username, hostname string,
) {
	// Дать слушателю и GTK main loop подняться перед первой регистрацией.
	time.Sleep(200 * time.Millisecond)

	var lastSeenAt string
	doUnregister := func() {
		if lastSeenAt == "" {
			return
		}
		_ = client.Unregister(username, hostname, lastSeenAt)
	}

	doRegister := func() {
		callback, err := callbackBaseURL(cfg)
		if err != nil {
			fmt.Printf("register skip: %v\n", err)
			return
		}
		resp, err := client.Register(api.RegisterRequest{
			Username:        username,
			Hostname:        hostname,
			CallbackBaseURL: callback,
		})
		if err != nil {
			fmt.Printf("register error: %v\n", err)
			return
		}
		lastSeenAt = resp.LastSeenAt
		fmt.Printf("registered: callback=%s pending=%d\n", callback, len(resp.Pending))
		for _, item := range resp.Pending {
			if err := deliver(item); err != nil {
				fmt.Printf("pending %s: %v\n", item.DeliveryID, err)
			}
		}
	}

	waitJitter := func(maxSec int) bool {
		if maxSec <= 0 {
			return true
		}
		delay := time.Duration(rand.IntN(maxSec+1)) * time.Second
		if delay <= 0 {
			return true
		}
		fmt.Printf("register jitter: ждём %s\n", delay)
		timer := time.NewTimer(delay)
		defer timer.Stop()
		select {
		case <-ctx.Done():
			return false
		case <-timer.C:
			return true
		}
	}

	// postinst: без паузы, частые повторы register, пока не выйдет срок.
	bootstrap := os.Getenv("OFFICE_NOTIFICATIONS_BOOTSTRAP") == "1"
	if bootstrap {
		deadline := time.Now().Add(50 * time.Second)
		for lastSeenAt == "" && time.Now().Before(deadline) {
			doRegister()
			if lastSeenAt != "" {
				break
			}
			timer := time.NewTimer(2 * time.Second)
			select {
			case <-ctx.Done():
				timer.Stop()
				doUnregister()
				return
			case <-timer.C:
			}
		}
		if lastSeenAt == "" {
			fmt.Println("bootstrap: регистрация не удалась за отведённое время")
			doUnregister()
			return
		}
	} else {
		firstJitter := cfg.ReregisterEverySeconds
		if firstJitter > 15 {
			firstJitter = 15
		}
		if !waitJitter(firstJitter) {
			doUnregister()
			return
		}
		doRegister()
	}

	ticker := time.NewTicker(time.Duration(cfg.ReregisterEverySeconds) * time.Second)
	defer ticker.Stop()

	periodicJitter := cfg.ReregisterEverySeconds / 3
	if periodicJitter < 1 {
		periodicJitter = 1
	}

	for {
		select {
		case <-ctx.Done():
			doUnregister()
			fmt.Println("agent stopped")
			return
		case <-ticker.C:
			if !waitJitter(periodicJitter) {
				doUnregister()
				return
			}
			doRegister()
		}
	}
}

// showItem показывает уведомление. ackNow=true — сразу подтвердить на сервере (чужой дубль);
// иначе ack уйдёт при закрытии окна пользователем (с повторами при сбое сети).
func showItem(cfg config.Config, client *api.Client, sender notify.Sender, gate *notify.Gate, item api.DeliveryItem) (ackNow bool, err error) {
	urgent := strings.EqualFold(item.Priority, "urgent")
	endHold, ok, sameDelivery := gate.TryBegin(item.PayloadID, item.DeliveryID)
	if !ok {
		if sameDelivery {
			fmt.Printf("skipped same open: %s (%s)\n", item.PayloadID, item.DeliveryID)
			return false, nil
		}
		fmt.Printf("skipped duplicate open: %s (%s)\n", item.PayloadID, item.DeliveryID)
		return true, nil
	}

	sess := session.Inspect()
	if !canDeliver(cfg, sess) && !urgent {
		endHold()
		return false, fmt.Errorf("skipped: session display=%v locked=%v (%s)",
			sess.HasDisplay, sess.Locked, sess.Detail)
	}

	// Картинку агент не скачивает (ни на диск, ни в RAM): при 8000 ПК это бьёт API.
	// Кнопка «Подробности» — только по клику пользователя.
	openURL := ""
	if strings.TrimSpace(item.ImageURL) != "" && item.PayloadID != "" {
		openURL = strings.TrimRight(client.BaseURL, "/") + "/api/v1/payloads/" + item.PayloadID + "/image"
	}
	title := item.Title
	onClosed := func() {
		endHold()
		// Ack в фоне с повторами: HTTP не должен тормозить закрытие окна.
		go ackWithRetry(client, item.DeliveryID)
	}
	if err := sender.Show(notify.ShowParams{
		Title:    title,
		Body:     item.Body,
		OpenURL:  openURL,
		Urgent:   urgent,
		OnClosed: onClosed,
	}); err != nil {
		endHold()
		return false, fmt.Errorf("show %s: %w", item.PayloadID, err)
	}
	fmt.Printf("shown: %s (%s)\n", item.Title, item.DeliveryID)
	return false, nil
}

func ackWithRetry(client *api.Client, deliveryID string) {
	delays := []time.Duration{0, 2 * time.Second, 5 * time.Second, 15 * time.Second, 30 * time.Second}
	var lastErr error
	for i, delay := range delays {
		if delay > 0 {
			time.Sleep(delay)
		}
		if err := client.Ack([]string{deliveryID}); err == nil {
			if i > 0 {
				fmt.Printf("ack ok after retry %s (attempt %d)\n", deliveryID, i+1)
			}
			return
		} else {
			lastErr = err
			fmt.Printf("ack attempt %d %s: %v\n", i+1, deliveryID, err)
		}
	}
	fmt.Printf("ack failed after retries %s: %v\n", deliveryID, lastErr)
}

func callbackBaseURL(cfg config.Config) (string, error) {
	ip, err := detectLocalIP(cfg.APIBaseURL)
	if err != nil {
		return "", err
	}
	return fmt.Sprintf("http://%s:%d", ip, cfg.ListenPort), nil
}

func detectLocalIP(apiBaseURL string) (string, error) {
	u, err := url.Parse(apiBaseURL)
	if err != nil {
		return "", fmt.Errorf("api_base_url: %w", err)
	}
	host := u.Hostname()
	port := u.Port()
	if port == "" {
		if u.Scheme == "https" {
			port = "443"
		} else {
			port = "80"
		}
	}
	candidates := make([]string, 0, 3)
	if host != "" && !isLoopbackHost(host) {
		candidates = append(candidates, net.JoinHostPort(host, port))
	}
	candidates = append(candidates, "8.8.8.8:80", "1.1.1.1:80")
	for _, dest := range candidates {
		if ip, ok := dialLocalIP(dest); ok && !ip.IsLoopback() {
			return ipToString(ip), nil
		}
	}
	if ip, err := firstNonLoopbackIPv4(); err == nil {
		return ip, nil
	}
	return "", fmt.Errorf("не удалось определить не-loopback IP для callback (api_base_url=%s)", apiBaseURL)
}

func isLoopbackHost(host string) bool {
	h := strings.ToLower(strings.TrimSpace(host))
	if h == "localhost" || h == "::1" {
		return true
	}
	if ip := net.ParseIP(h); ip != nil {
		return ip.IsLoopback()
	}
	return false
}

func dialLocalIP(dest string) (net.IP, bool) {
	conn, err := net.DialTimeout("udp", dest, 2*time.Second)
	if err != nil {
		return nil, false
	}
	defer conn.Close()
	addr, ok := conn.LocalAddr().(*net.UDPAddr)
	if !ok || addr.IP == nil {
		return nil, false
	}
	return addr.IP, true
}

func ipToString(ip net.IP) string {
	if v4 := ip.To4(); v4 != nil {
		return v4.String()
	}
	return ip.String()
}

func firstNonLoopbackIPv4() (string, error) {
	ifaces, err := net.Interfaces()
	if err != nil {
		return "", err
	}
	for _, iface := range ifaces {
		if iface.Flags&net.FlagUp == 0 || iface.Flags&net.FlagLoopback != 0 {
			continue
		}
		addrs, err := iface.Addrs()
		if err != nil {
			continue
		}
		for _, a := range addrs {
			var ip net.IP
			switch v := a.(type) {
			case *net.IPNet:
				ip = v.IP
			case *net.IPAddr:
				ip = v.IP
			}
			if ip == nil || ip.IsLoopback() {
				continue
			}
			if v4 := ip.To4(); v4 != nil {
				return v4.String(), nil
			}
		}
	}
	return "", fmt.Errorf("нет активного IPv4")
}

func canDeliver(cfg config.Config, sess session.Status) bool {
	if cfg.Session.RequireDisplay && !sess.HasDisplay {
		return false
	}
	if !sess.KnownLock {
		return true
	}
	if sess.Locked && (cfg.Session.SkipWhenLocked || cfg.Session.RequireUnlocked) {
		return false
	}
	return true
}

func currentUsername() string {
	if u := os.Getenv("USER"); u != "" {
		return u
	}
	if u := os.Getenv("LOGNAME"); u != "" {
		return u
	}
	cu, err := user.Current()
	if err == nil && cu.Username != "" {
		return cu.Username
	}
	return "unknown"
}

func fatalf(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
