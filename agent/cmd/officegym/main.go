package main

import (
	"context"
	"flag"
	"fmt"
	"net"
	"net/url"
	"os"
	"os/signal"
	"os/user"
	"strings"
	"syscall"
	"time"

	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/api"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/config"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/imagecache"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/notify"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/session"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/webhook"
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
		if err := sender.Show("Office Gymnastics", "Тестовое уведомление агента", ""); err != nil {
			fatalf("уведомление: %v", err)
		}
		fmt.Println("тестовое уведомление отправлено")
		return
	}

	runDaemon(cfg, sender, gate)
}

func runDaemon(cfg config.Config, sender notify.Sender, gate *notify.Gate) {
	client := api.New(cfg.APIBaseURL, cfg.AgentToken)
	username := currentUsername()
	hostname, _ := os.Hostname()

	deliver := func(item api.DeliveryItem) error {
		return showItem(cfg, client, sender, gate, item)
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
		fmt.Printf("registered: callback=%s pending=%d\n", callback, len(resp.Pending))
		var acked []string
		for _, item := range resp.Pending {
			if err := deliver(item); err != nil {
				fmt.Printf("pending %s: %v\n", item.DeliveryID, err)
				continue
			}
			acked = append(acked, item.DeliveryID)
		}
		if err := client.Ack(acked); err != nil {
			fmt.Printf("ack error: %v\n", err)
		}
	}

	doRegister()
	ticker := time.NewTicker(time.Duration(cfg.ReregisterEverySeconds) * time.Second)
	defer ticker.Stop()

	fmt.Printf("agent started: webhook %s, api=%s\n", cfg.ListenAddr(), cfg.APIBaseURL)

	for {
		select {
		case <-ctx.Done():
			_ = client.Unregister(username, hostname)
			fmt.Println("agent stopped")
			return
		case err := <-serverErr:
			fatalf("webhook server: %v", err)
		case <-ticker.C:
			doRegister()
		}
	}
}

func showItem(cfg config.Config, client *api.Client, sender notify.Sender, gate *notify.Gate, item api.DeliveryItem) error {
	urgent := strings.EqualFold(item.Priority, "urgent")
	if gate.Busy() && !urgent {
		return fmt.Errorf("skipped: previous notification still open")
	}

	sess := session.Inspect()
	if !canDeliver(cfg, sess) && !urgent {
		return fmt.Errorf("skipped: session display=%v locked=%v (%s)",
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
	if err := sender.Show(title, item.Body, imagePath); err != nil {
		return fmt.Errorf("show %s: %w", item.KindCode, err)
	}
	gate.Hold(time.Duration(cfg.ExpireSeconds) * time.Second)
	fmt.Printf("shown: %s (%s)\n", item.KindCode, item.DeliveryID)
	return nil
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
	if host == "" {
		host = "127.0.0.1"
	}
	port := u.Port()
	if port == "" {
		if u.Scheme == "https" {
			port = "443"
		} else {
			port = "80"
		}
	}
	conn, err := net.DialTimeout("udp", net.JoinHostPort(host, port), 2*time.Second)
	if err != nil {
		// Fallback: любой исходящий маршрут.
		conn, err = net.DialTimeout("udp", "8.8.8.8:80", 2*time.Second)
		if err != nil {
			return "", fmt.Errorf("определение IP: %w", err)
		}
	}
	defer conn.Close()
	addr, ok := conn.LocalAddr().(*net.UDPAddr)
	if !ok || addr.IP == nil {
		return "", fmt.Errorf("не удалось определить локальный IP")
	}
	ip := addr.IP.To4()
	if ip == nil {
		ip = addr.IP
	}
	return ip.String(), nil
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
