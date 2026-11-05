package notify

import (
	"bufio"
	"context"
	"fmt"
	"io"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Sender показывает desktop-уведомление через notify-send (fly-notifications на Astra).
// ExpireSeconds: 0 — висит до закрытия пользователем; >0 — автоскрытие через N секунд.
type Sender struct {
	ExpireSeconds int
}

// Show показывает уведомление. onClosed вызывается один раз при закрытии:
// крестик Fly / таймаут / CloseNotification — сигнал D-Bus NotificationClosed.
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
	notifySendPath, err := exec.LookPath("notify-send")
	if err != nil {
		return err
	}
	hasImage := false
	if imagePath != "" {
		if _, err := os.Stat(imagePath); err == nil {
			hasImage = true
		}
	}

	body := message
	args := []string{
		"--app-name=OfficeNotifications",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
		"--print-id",
	}
	if hasImage {
		if body == "" {
			body = "Нажмите на уведомление, чтобы посмотреть изображение полностью"
		} else if !strings.Contains(strings.ToLower(body), "открыть изображение") {
			body = body + "\n\nНажмите «Открыть изображение», чтобы посмотреть полностью"
		}
		args = append(args,
			"--hint=string:image-path:"+imagePath,
			"--icon="+imagePath,
			"--action=default=Открыть изображение",
		)
	}
	args = append(args, title, body)

	cmd := exec.Command(notifySendPath, args...)
	cmd.Env = os.Environ()
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	var stderrBuf strings.Builder
	cmd.Stderr = &stderrBuf
	if err := cmd.Start(); err != nil {
		return err
	}

	id, idErr := readNotificationID(stdout)
	timeout := time.Duration(expireSec) * time.Second
	if timeout <= 0 {
		timeout = 24 * time.Hour
	}

	// Крестик Fly / таймаут → NotificationClosed → onClosed (ack на бэке).
	// Параллельно ждём выход notify-send (действие или закрытие), как запасной путь.
	if idErr != nil {
		fmt.Printf("warn: не удалось прочитать id уведомления: %v\n", idErr)
		go func() {
			_, _ = io.Copy(io.Discard, stdout)
			_ = cmd.Wait()
			onClosed()
		}()
		return nil
	}

	go waitNotificationClosed(id, timeout, onClosed)
	go func() {
		rest, _ := io.ReadAll(stdout)
		_ = cmd.Wait()
		if hasImage && actionInvoked(string(rest)) {
			openImage(imagePath)
		}
		// Если D-Bus не поймал закрытие, а процесс уже вышел — всё равно ack.
		onClosed()
	}()
	return nil
}

func readNotificationID(r io.Reader) (uint32, error) {
	br := bufio.NewReader(r)
	line, err := br.ReadString('\n')
	if err != nil && len(strings.TrimSpace(line)) == 0 {
		return 0, err
	}
	idStr := strings.TrimSpace(line)
	if idStr == "" {
		return 0, fmt.Errorf("пустой id от notify-send")
	}
	id, err := strconv.ParseUint(idStr, 10, 32)
	if err != nil {
		return 0, fmt.Errorf("разбор id %q: %w", idStr, err)
	}
	return uint32(id), nil
}

func actionInvoked(stdout string) bool {
	for _, line := range strings.Split(stdout, "\n") {
		if strings.TrimSpace(line) == "default" {
			return true
		}
	}
	return false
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
