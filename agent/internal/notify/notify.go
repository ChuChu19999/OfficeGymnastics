package notify

import (
	"bufio"
	"bytes"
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
// При наличии imagePath — превью (image-path) и действие «Открыть изображение».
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
	hasImage := false
	if imagePath != "" {
		if _, err := os.Stat(imagePath); err == nil {
			hasImage = true
		}
	}

	if hasImage {
		return s.notifySendWithImage(path, title, message, imagePath, expireSec, onClosed)
	}
	return s.notifySendPlain(path, title, message, expireSec, onClosed)
}

func (s Sender) notifySendWithImage(
	notifySendPath, title, message, imagePath string,
	expireSec int,
	onClosed func(),
) error {
	body := message
	if body == "" {
		body = "Нажмите на уведомление, чтобы посмотреть изображение полностью"
	} else if !strings.Contains(strings.ToLower(body), "открыть изображение") {
		body = body + "\n\nНажмите «Открыть изображение», чтобы посмотреть полностью"
	}
	args := []string{
		"--app-name=OfficeNotifications",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
		"--hint=string:image-path:" + imagePath,
		"--icon=" + imagePath,
		// default — клик по пузырьку; на части DE дополнительно рисуется кнопка.
		"--action=default=Открыть изображение",
		title,
		body,
	}
	cmd := exec.Command(notifySendPath, args...)
	cmd.Env = os.Environ()
	var stdout bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stdout
	if err := cmd.Start(); err != nil {
		return err
	}
	go func() {
		defer onClosed()
		_ = cmd.Wait()
		for _, line := range strings.Split(stdout.String(), "\n") {
			if strings.TrimSpace(line) == "default" {
				openImage(imagePath)
				return
			}
		}
	}()
	return nil
}

func (s Sender) notifySendPlain(notifySendPath, title, message string, expireSec int, onClosed func()) error {
	args := []string{
		"--app-name=OfficeNotifications",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
		"--print-id",
		title,
		message,
	}
	cmd := exec.Command(notifySendPath, args...)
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

func openImage(imagePath string) {
	viewers := []string{"xdg-open", "fly-images", "gwenview", "eog", "feh", "ristretto"}
	for _, name := range viewers {
		bin, err := exec.LookPath(name)
		if err != nil {
			continue
		}
		cmd := exec.Command(bin, imagePath)
		cmd.Env = os.Environ()
		if err := cmd.Start(); err == nil {
			return
		}
	}
	fmt.Printf("warn: не удалось открыть изображение %s (нет xdg-open/просмотрщика)\n", imagePath)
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
