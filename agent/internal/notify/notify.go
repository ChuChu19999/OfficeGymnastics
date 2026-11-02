package notify

import (
	"bufio"
	"context"
	"fmt"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Sender показывает desktop-уведомление через notify-send (без fly-dialog).
// ExpireSeconds: 0 — висит до закрытия пользователем; >0 — автоскрытие через N секунд.
type Sender struct {
	ExpireSeconds int
}

// Show показывает уведомление. onClosed вызывается один раз, когда окно закрыто
// (пользователем, по таймауту или если наблюдение за D-Bus недоступно).
func (s Sender) Show(title, message, imagePath string, onClosed func()) error {
	done := onceFunc(onClosed)
	expire := s.ExpireSeconds
	if expire < 0 {
		expire = 0
	}
	if err := s.notifySend(title, message, imagePath, expire, done); err != nil {
		done()
		return fmt.Errorf("не удалось показать уведомление: %w", err)
	}
	return nil
}

func onceFunc(fn func()) func() {
	var once sync.Once
	return func() {
		if fn == nil {
			return
		}
		once.Do(fn)
	}
}

func (s Sender) notifySend(title, message, imagePath string, expireSec int, onClosed func()) error {
	path, err := exec.LookPath("notify-send")
	if err != nil {
		return err
	}
	args := []string{
		"--app-name=OfficeGymnastics",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
		"--print-id",
	}
	if imagePath != "" {
		if _, err := os.Stat(imagePath); err == nil {
			args = append(args, "--icon="+imagePath)
		}
	}
	args = append(args, title, message)
	cmd := exec.Command(path, args...)
	cmd.Env = os.Environ()
	out, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("%w (%s)", err, strings.TrimSpace(string(out)))
	}
	idStr := strings.TrimSpace(string(out))
	id, parseErr := strconv.ParseUint(idStr, 10, 32)
	timeout := time.Duration(expireSec) * time.Second
	if timeout <= 0 {
		timeout = 24 * time.Hour
	}
	if parseErr != nil {
		go func() {
			time.Sleep(timeout)
			onClosed()
		}()
		return nil
	}
	go waitNotificationClosed(uint32(id), timeout, onClosed)
	return nil
}

func waitNotificationClosed(id uint32, timeout time.Duration, onClosed func()) {
	defer onClosed()
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()

	if path, err := exec.LookPath("gdbus"); err == nil {
		if waitGdbus(ctx, path, id) {
			return
		}
	}
	if path, err := exec.LookPath("dbus-monitor"); err == nil {
		if waitDbusMonitor(ctx, path, id) {
			return
		}
	}
	<-ctx.Done()
}

func waitGdbus(ctx context.Context, gdbusPath string, id uint32) bool {
	cmd := exec.CommandContext(ctx, gdbusPath, "monitor", "--session", "--dest", "org.freedesktop.Notifications")
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return false
	}
	if err := cmd.Start(); err != nil {
		return false
	}
	defer func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}()

	scanner := bufio.NewScanner(stdout)
	for scanner.Scan() {
		select {
		case <-ctx.Done():
			return false
		default:
		}
		line := scanner.Text()
		if !strings.Contains(line, "NotificationClosed") {
			continue
		}
		chunk := line
		if scanner.Scan() {
			chunk += " " + scanner.Text()
		}
		if containsNotificationID(chunk, id) {
			return true
		}
	}
	return false
}

func waitDbusMonitor(ctx context.Context, dbusMonitorPath string, id uint32) bool {
	cmd := exec.CommandContext(ctx, dbusMonitorPath, "--session",
		"interface='org.freedesktop.Notifications',member='NotificationClosed'")
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return false
	}
	if err := cmd.Start(); err != nil {
		return false
	}
	defer func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}()

	scanner := bufio.NewScanner(stdout)
	want := fmt.Sprintf("uint32 %d", id)
	for scanner.Scan() {
		select {
		case <-ctx.Done():
			return false
		default:
		}
		if strings.Contains(scanner.Text(), want) {
			return true
		}
	}
	return false
}

func containsNotificationID(text string, id uint32) bool {
	return strings.Contains(text, fmt.Sprintf("uint32 %d", id)) ||
		strings.Contains(text, fmt.Sprintf("(%d,", id))
}
