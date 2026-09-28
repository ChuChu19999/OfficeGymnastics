package main

import (
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/USER/OfficeGymnastics/internal/config"
	"github.com/USER/OfficeGymnastics/internal/notify"
	"github.com/USER/OfficeGymnastics/internal/schedule"
	"github.com/USER/OfficeGymnastics/internal/session"
	"github.com/USER/OfficeGymnastics/internal/singleinstance"
	"github.com/USER/OfficeGymnastics/internal/state"
)

func main() {
	configPath := flag.String("config", "", "путь к config.json (по умолчанию рядом с программой)")
	installAutostart := flag.Bool("install-autostart", false, "добавить автозапуск в ~/.config/autostart без sudo")
	removeAutostart := flag.Bool("remove-autostart", false, "убрать автозапуск из ~/.config/autostart")
	once := flag.Bool("once", false, "показать тестовое уведомление и выйти")
	flag.Parse()

	baseDir, err := appDir()
	if err != nil {
		fatalf("каталог программы: %v", err)
	}
	if *configPath == "" {
		*configPath = filepath.Join(baseDir, "config.json")
	}

	cfg, err := config.Load(*configPath)
	if err != nil {
		fatalf("конфиг: %v", err)
	}

	if !filepath.IsAbs(cfg.StateFile) {
		cfg.StateFile = filepath.Join(baseDir, cfg.StateFile)
	}

	exe, err := os.Executable()
	if err != nil {
		fatalf("путь к программе: %v", err)
	}
	exe, err = filepath.Abs(exe)
	if err != nil {
		fatalf("абсолютный путь: %v", err)
	}

	if *installAutostart {
		if err := writeAutostart(exe, *configPath); err != nil {
			fatalf("автозапуск: %v", err)
		}
		fmt.Println("автозапуск установлен")
		return
	}
	if *removeAutostart {
		if err := removeAutostartFile(); err != nil {
			fatalf("удаление автозапуска: %v", err)
		}
		fmt.Println("автозапуск удалён")
		return
	}

	sender := notify.Sender{ExpireSeconds: cfg.ExpireSeconds}
	if *once {
		if err := sender.Show(cfg.Title, cfg.Message); err != nil {
			fatalf("уведомление: %v", err)
		}
		fmt.Println("тестовое уведомление отправлено")
		return
	}

	lock, err := singleinstance.Acquire(filepath.Join(baseDir, "data", "officegym.lock"))
	if err != nil {
		fatalf("%v", err)
	}
	defer lock.Release()

	store := state.Open(cfg.StateFile)
	snap, err := store.Load()
	if err != nil {
		fatalf("состояние: %v", err)
	}
	engine := schedule.New(cfg)

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)

	ticker := time.NewTicker(time.Duration(cfg.CheckEverySeconds) * time.Second)
	defer ticker.Stop()

	runTick := func() {
		var err error
		snap, err = store.Load()
		if err != nil {
			return
		}
		now := time.Now()
		sess := session.Inspect()

		if due, next, _ := engine.PendingDue(now, snap); due {
			if canDeliver(cfg, sess) {
				if err := sender.Show(cfg.Title, cfg.Message); err == nil {
					snap = schedule.ClearPending(next)
					_ = store.Save(snap)
				}
			} else {
				snap = next
				_ = store.Save(snap)
			}
			return
		} else if next.PendingAt == "" && snap.PendingAt != "" {
			snap = next
			_ = store.Save(snap)
		}

		dec := engine.Evaluate(now, snap)
		snap = dec.Snap
		if !dec.ShouldNotify {
			_ = store.Save(snap)
			return
		}

		if canDeliver(cfg, sess) {
			if err := sender.Show(cfg.Title, cfg.Message); err != nil {
				if cfg.Session.DeferWhenLocked {
					snap = schedule.MarkDeferred(snap, now, dec.Reason)
				}
			} else {
				snap = schedule.ClearPending(snap)
			}
			_ = store.Save(snap)
			return
		}

		if cfg.Session.DeferWhenLocked || cfg.Session.SkipWhenLocked {
			snap = schedule.MarkDeferred(snap, now, dec.Reason)
		}
		_ = store.Save(snap)
	}

	runTick()
	for {
		select {
		case <-stop:
			return
		case <-ticker.C:
			runTick()
		}
	}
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

func appDir() (string, error) {
	exe, err := os.Executable()
	if err != nil {
		return "", err
	}
	exe, err = filepath.EvalSymlinks(exe)
	if err != nil {
		return filepath.Dir(exe), nil
	}
	return filepath.Dir(exe), nil
}

func writeAutostart(exe, configPath string) error {
	home, err := os.UserHomeDir()
	if err != nil {
		return err
	}
	dir := filepath.Join(home, ".config", "autostart")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	path := filepath.Join(dir, "officegymnastics.desktop")
	content := fmt.Sprintf(`[Desktop Entry]
Type=Application
Version=1.0
Name=Office Gymnastics
Comment=Напоминания о производственной гимнастике
Exec=%s -config %s
Icon=preferences-desktop-screensaver
Terminal=false
Categories=Utility;
X-GNOME-Autostart-enabled=true
StartupNotify=false
`, desktopQuote(exe), desktopQuote(configPath))
	return os.WriteFile(path, []byte(content), 0o644)
}

func removeAutostartFile() error {
	home, err := os.UserHomeDir()
	if err != nil {
		return err
	}
	path := filepath.Join(home, ".config", "autostart", "officegymnastics.desktop")
	err = os.Remove(path)
	if err != nil && !os.IsNotExist(err) {
		return err
	}
	return nil
}

func desktopQuote(value string) string {
	value = filepath.Clean(value)
	if strings.ContainsAny(value, " \t\"'\\") {
		return `"` + strings.ReplaceAll(value, `"`, `\"`) + `"`
	}
	return value
}

func fatalf(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
