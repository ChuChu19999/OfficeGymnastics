package main

import (
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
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

const (
	installFileName = "officegymnastics"
	daemonEnv       = "OFFICEGYM_DAEMON"
)

func main() {
	configPath := flag.String("config", "", "внешний config.json только для отладки; по умолчанию используется встроенный")
	uninstall := flag.Bool("uninstall", false, "убрать автозапуск и удалить установленную копию из профиля")
	once := flag.Bool("once", false, "показать тестовое уведомление и выйти")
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

	dataDir, err := userDataDir()
	if err != nil {
		fatalf("каталог данных: %v", err)
	}
	if err := os.MkdirAll(dataDir, 0o755); err != nil {
		fatalf("каталог данных: %v", err)
	}

	exe, err := currentExe()
	if err != nil {
		fatalf("путь к программе: %v", err)
	}

	if *uninstall {
		if err := uninstallApp(dataDir); err != nil {
			fatalf("удаление: %v", err)
		}
		fmt.Println("фоновый процесс остановлен, автозапуск и копия в профиле удалены")
		return
	}

	installed, err := ensureInstalled(exe)
	if err != nil {
		fatalf("установка в профиль: %v", err)
	}

	sender := notify.Sender{ExpireSeconds: cfg.ExpireSeconds}
	if *once {
		if err := sender.Show(cfg.Title, cfg.Message); err != nil {
			fatalf("уведомление: %v", err)
		}
		fmt.Println("тестовое уведомление отправлено")
		return
	}

	// Если запустили «установочную» копию — переключаемся на установленную.
	if !samePath(exe, installed) {
		if err := execInstalled(installed, os.Args[1:]); err != nil {
			fatalf("запуск установленной копии: %v", err)
		}
		return
	}

	// Обычный запуск сразу уходит в фон; терминал можно закрыть.
	if os.Getenv(daemonEnv) != "1" {
		if err := detach(installed, os.Args[1:]); err != nil {
			fatalf("запуск в фоне: %v", err)
		}
		return
	}

	lock, err := singleinstance.Acquire(filepath.Join(dataDir, "officegym.lock"))
	if err != nil {
		fatalf("%v", err)
	}
	defer lock.Release()

	store := state.Open(filepath.Join(dataDir, "state.json"))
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

func currentExe() (string, error) {
	exe, err := os.Executable()
	if err != nil {
		return "", err
	}
	if resolved, err := filepath.EvalSymlinks(exe); err == nil {
		exe = resolved
	}
	return filepath.Abs(exe)
}

func userDataDir() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(home, ".local", "share", "officegymnastics"), nil
}

func installPath() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(home, ".local", "bin", installFileName), nil
}

func ensureInstalled(current string) (string, error) {
	target, err := installPath()
	if err != nil {
		return "", err
	}
	if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
		return "", err
	}
	if !samePath(current, target) {
		if err := copyFile(current, target); err != nil {
			return "", err
		}
	}
	if err := os.Chmod(target, 0o755); err != nil {
		return "", err
	}
	if err := writeAutostart(target); err != nil {
		return "", err
	}
	return target, nil
}

func copyFile(src, dst string) error {
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()

	tmp := dst + ".tmp"
	out, err := os.OpenFile(tmp, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o755)
	if err != nil {
		return err
	}
	if _, err := io.Copy(out, in); err != nil {
		_ = out.Close()
		_ = os.Remove(tmp)
		return err
	}
	if err := out.Close(); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	return os.Rename(tmp, dst)
}

func samePath(a, b string) bool {
	a = filepath.Clean(a)
	b = filepath.Clean(b)
	return a == b
}

func execInstalled(path string, args []string) error {
	cmd := exec.Command(path, args...)
	cmd.Env = os.Environ()
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	return cmd.Run()
}

func writeAutostart(exe string) error {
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
Exec=env %s=1 %s
Icon=preferences-desktop-screensaver
Terminal=false
Categories=Utility;
X-GNOME-Autostart-enabled=true
StartupNotify=false
`, daemonEnv, desktopQuote(exe))
	return os.WriteFile(path, []byte(content), 0o644)
}

func uninstallApp(dataDir string) error {
	stopRunningDaemon(dataDir)
	if err := removeAutostartFile(); err != nil {
		return err
	}
	target, err := installPath()
	if err != nil {
		return err
	}
	if err := os.Remove(target); err != nil && !os.IsNotExist(err) {
		return err
	}
	lockPath := filepath.Join(dataDir, "officegym.lock")
	_ = os.Remove(lockPath)
	return nil
}

func stopRunningDaemon(dataDir string) {
	lockPath := filepath.Join(dataDir, "officegym.lock")
	if data, err := os.ReadFile(lockPath); err == nil {
		var pid int
		if _, err := fmt.Sscanf(strings.TrimSpace(string(data)), "%d", &pid); err == nil && pid > 0 && pid != os.Getpid() {
			terminatePID(pid)
		}
	}
	// На случай, если lock устарел или процесс перезапускался.
	_ = exec.Command("pkill", "-x", installFileName).Run()
	time.Sleep(300 * time.Millisecond)
	_ = exec.Command("pkill", "-9", "-x", installFileName).Run()
}

func terminatePID(pid int) {
	proc, err := os.FindProcess(pid)
	if err != nil {
		return
	}
	_ = proc.Signal(syscall.SIGTERM)
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if err := proc.Signal(syscall.Signal(0)); err != nil {
			return
		}
		time.Sleep(100 * time.Millisecond)
	}
	_ = proc.Signal(syscall.SIGKILL)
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
