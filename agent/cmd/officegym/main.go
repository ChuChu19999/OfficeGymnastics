package main

import (
	"flag"
	"fmt"
	"os"
	"os/signal"
	"os/user"
	"syscall"
	"time"

	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/api"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/config"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/imagecache"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/notify"
	"git.gd-urengpy.gazprom.ru/ORIV/OfficeGymnastics/internal/session"
)

func main() {
	configPath := flag.String("config", "", "внешний config.json только для отладки")
	notifyFlag := flag.Bool("notify", false, "один тик API и выход")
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

	switch {
	case *once:
		if err := sender.Show("Office Gymnastics", "Тестовое уведомление агента", ""); err != nil {
			fatalf("уведомление: %v", err)
		}
		fmt.Println("тестовое уведомление отправлено")
	case *notifyFlag:
		if err := runNotify(cfg, sender, gate); err != nil {
			fmt.Printf("error: %v\n", err)
			os.Exit(1)
		}
	default:
		runDaemon(cfg, sender, gate)
	}
}

func runDaemon(cfg config.Config, sender notify.Sender, gate *notify.Gate) {
	fmt.Printf("agent started: poll every %ds, api=%s\n", cfg.PollEverySeconds, cfg.APIBaseURL)
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)

	ticker := time.NewTicker(time.Duration(cfg.PollEverySeconds) * time.Second)
	defer ticker.Stop()

	if err := runNotify(cfg, sender, gate); err != nil {
		fmt.Printf("error: %v\n", err)
	}

	for {
		select {
		case <-stop:
			fmt.Println("agent stopped")
			return
		case <-ticker.C:
			if err := runNotify(cfg, sender, gate); err != nil {
				fmt.Printf("error: %v\n", err)
			}
		}
	}
}

func runNotify(cfg config.Config, sender notify.Sender, gate *notify.Gate) error {
	if gate.Busy() {
		fmt.Println("skipped: previous notification still open")
		return nil
	}

	sess := session.Inspect()
	if !canDeliver(cfg, sess) {
		fmt.Printf("skipped: session display=%v locked=%v known=%v (%s)\n",
			sess.HasDisplay, sess.Locked, sess.KnownLock, sess.Detail)
		return nil
	}

	username := currentUsername()
	hostname, _ := os.Hostname()
	client := api.New(cfg.APIBaseURL, cfg.AgentToken)
	resp, err := client.Tick(api.TickRequest{
		Username: username,
		Hostname: hostname,
		Kinds:    cfg.Kinds,
	})
	if err != nil {
		return err
	}
	if len(resp.Items) == 0 {
		fmt.Println("nothing")
		return nil
	}

	// Одно уведомление за раз: tick не вызываем, пока gate занят, на сервере — не больше одного item.
	item := resp.Items[0]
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
