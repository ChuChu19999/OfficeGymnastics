package main

import (
	"context"
	"flag"
	"fmt"
	"math/rand/v2"
	"net"
	"net/url"
	"os"
	"os/signal"
	"os/user"
	"strings"
	"syscall"
	"time"

	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/api"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/config"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/imagecache"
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

	sender := notify.Sender{ExpireSeconds: cfg.ExpireSeconds}
	gate := &notify.Gate{}

	if *once {
		closed := make(chan struct{})
		if err := sender.Show("Office Notifications", "Тестовое уведомление агента", "", func() {
			close(closed)
		}); err != nil {
			fatalf("уведомление: %v", err)
		}
		fmt.Println("тестовое уведомление отправлено, ожидаю закрытия...")
		<-closed
		return
	}

	runDaemon(cfg, sender, gate)
}

func runDaemon(cfg config.Config, sender notify.Sender, gate *notify.Gate) {
	if err := imagecache.Clear(); err != nil {
		fmt.Printf("warn: очистка кэша изображений: %v\n", err)
	} else {
		fmt.Println("image cache cleared")
	}

	client := api.New(cfg.APIBaseURL, cfg.AgentToken)
	username := currentUsername()
	hostname, _ := os.Hostname()

	deliver := func(item api.DeliveryItem) error {
		ackNow, err := showItem(cfg, client, sender, gate, item)
		if err != nil {
			return err
		}
		if ackNow {
			if ackErr := client.Ack([]string{item.DeliveryID}); ackErr != nil {
				fmt.Printf("ack error %s: %v\n", item.DeliveryID, ackErr)
			}
		}
		return nil
	}

	handler := webhook.NewNotifyHandler(cfg.AgentToken, deliver)
	serverErr := make(chan error, 1)
	go func() {
		serverErr <- webhook.ListenAndServe(cfg.ListenAddr(), handler)
	}()

	// Дать слушателю подняться перед первой регистрацией.
	time.Sleep(200 * time.Millisecond)

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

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
			Kinds:           cfg.Kinds,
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

	// Случайная пауза, чтобы 8000 ПК не стучались в API одновременно.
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

	// Первый register быстрее: при dpkg старый процесс уже мог снять регистрацию.
	firstJitter := cfg.ReregisterEverySeconds
	if firstJitter > 15 {
		firstJitter = 15
	}
	if !waitJitter(firstJitter) {
		doUnregister()
		return
	}
	doRegister()
	ticker := time.NewTicker(time.Duration(cfg.ReregisterEverySeconds) * time.Second)
	defer ticker.Stop()

	fmt.Printf("agent started: webhook %s, api=%s\n", cfg.ListenAddr(), cfg.APIBaseURL)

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
		case err := <-serverErr:
			doUnregister()
			fatalf("webhook server: %v", err)
		case <-ticker.C:
			if !waitJitter(periodicJitter) {
				doUnregister()
				return
			}
			doRegister()
		}
	}
}

// showItem показывает уведомление. ackNow=true — сразу подтвердить на сервере (дубль);
// иначе ack уйдёт при закрытии окна пользователем.
func showItem(cfg config.Config, client *api.Client, sender notify.Sender, gate *notify.Gate, item api.DeliveryItem) (ackNow bool, err error) {
	urgent := strings.EqualFold(item.Priority, "urgent")
	endHold, ok := gate.TryBegin(item.KindCode, item.PayloadID)
	if !ok {
		// Окно того же вида+уведомления ещё на экране — не ack, иначе сервер шлёт новое.
		fmt.Printf("skipped duplicate open: %s/%s (%s)\n", item.KindCode, item.PayloadID, item.DeliveryID)
		return false, nil
	}

	sess := session.Inspect()
	if !canDeliver(cfg, sess) && !urgent {
		endHold()
		return false, fmt.Errorf("skipped: session display=%v locked=%v (%s)",
			sess.HasDisplay, sess.Locked, sess.Detail)
	}

	imagePath := ""
	if item.ImageURL != "" {
		data, contentType, err := client.DownloadImage(item.ImageURL)
		if err != nil {
			fmt.Printf("warn: image %s: %v\n", item.PayloadID, err)
		} else {
			path, err := imagecache.Ensure(item.ImageChecksum, data, contentType)
			if err != nil {
				fmt.Printf("warn: cache %s: %v\n", item.PayloadID, err)
			} else {
				imagePath = path
			}
		}
	}
	title := item.Title
	if title == "" {
		title = item.KindName
	}
	if title == "" {
		title = item.KindCode
	}
	onClosed := func() {
		endHold()
		if ackErr := client.Ack([]string{item.DeliveryID}); ackErr != nil {
			fmt.Printf("ack on close %s: %v\n", item.DeliveryID, ackErr)
		}
	}
	if err := sender.Show(title, item.Body, imagePath, onClosed); err != nil {
		endHold()
		return false, fmt.Errorf("show %s: %w", item.KindCode, err)
	}
	fmt.Printf("shown: %s (%s)\n", item.KindCode, item.DeliveryID)
	return false, nil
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
	// Dial к API даёт IP исходящего интерфейса; при api на 127.0.0.1 это loopback —
	// для webhook он бесполезен (сервер стучится сам в себя).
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
