package notify

import (
	"bufio"
	"context"
	"fmt"
	"html"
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

// Show показывает уведомление. onClosed — только по NotificationClosed / таймауту.
// Браузер открывается только по ActionInvoked / stdout «default», никогда по закрытию.
// На Fly в теле: кликабельный текст, ссылка «Открыть изображение» и иконка — все ведут на картинку.
func (s Sender) Show(title, message, openURL string, onClosed func()) error {
	done := onceFunc(onClosed)
	expire := s.ExpireSeconds
	if expire < 0 {
		expire = 0
	}
	if err := s.notifySend(title, message, openURL, expire, done); err != nil {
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

func (s Sender) notifySend(title, message, openURL string, expireSec int, onClosed func()) error {
	notifySendPath, err := exec.LookPath("notify-send")
	if err != nil {
		return err
	}
	canOpen := strings.TrimSpace(openURL) != ""

	body := buildBody(message, openURL)
	args := []string{
		"--app-name=OfficeNotifications",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
		"--print-id",
	}
	if canOpen {
		// default — клик по телу; на Fly дополнительно есть HTML-ссылка в body.
		args = append(args, "--action=default=Открыть изображение")
	}
	args = append(args, title, body)

	cmd := exec.Command(notifySendPath, args...)
	cmd.Env = os.Environ()
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	cmd.Stderr = io.Discard
	if err := cmd.Start(); err != nil {
		return err
	}

	id, idErr := readNotificationID(stdout)
	timeout := time.Duration(expireSec) * time.Second
	if timeout <= 0 {
		timeout = 24 * time.Hour
	}

	openOnce := onceFunc(func() {
		if canOpen {
			openInBrowser(openURL)
		}
	})

	go func() {
		rest, _ := io.ReadAll(stdout)
		_ = cmd.Wait()
		if canOpen && actionInvoked(string(rest)) {
			openOnce()
		}
	}()

	if idErr != nil {
		fmt.Printf("warn: не удалось прочитать id уведомления: %v\n", idErr)
		go func() {
			timer := time.NewTimer(timeout)
			defer timer.Stop()
			<-timer.C
			onClosed()
		}()
		return nil
	}

	go watchNotification(id, timeout, onClosed, openOnce)
	return nil
}

func buildBody(message, openURL string) string {
	msg := strings.TrimSpace(message)
	if strings.TrimSpace(openURL) == "" {
		return msg
	}
	// Fly: HTML-ссылки в теле тоста. Три способа открыть картинку (пока все сразу):
	// клик по тексту, «Открыть изображение», иконка; плюс --action=default на клик по телу.
	safeURL := html.EscapeString(openURL)
	openText := fmt.Sprintf(`<a href="%s">Открыть изображение</a>`, safeURL)
	icon := fmt.Sprintf(`<a href="%s" title="Открыть изображение">🖼</a>`, safeURL)
	if msg == "" {
		return openText + "<br/>" + icon
	}
	safeMsg := html.EscapeString(msg)
	safeMsg = strings.ReplaceAll(safeMsg, "\n", "<br/>")
	clickableMsg := fmt.Sprintf(`<a href="%s">%s</a>`, safeURL, safeMsg)
	return clickableMsg + "<br/><br/>" + openText + "<br/>" + icon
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
		key := strings.TrimSpace(line)
		if key == "default" || key == "open" {
			return true
		}
	}
	return false
}

func openInBrowser(rawURL string) {
	browsers := []string{
		"yandex-browser",
		"yandex-browser-stable",
		"yandex-browser-beta",
		"yandex-browser-corporate",
	}
	for _, name := range browsers {
		bin, err := exec.LookPath(name)
		if err != nil {
			continue
		}
		cmd := exec.Command(bin, rawURL)
		cmd.Env = os.Environ()
		if err := cmd.Start(); err == nil {
			return
		}
	}
	if bin, err := exec.LookPath("xdg-open"); err == nil {
		cmd := exec.Command(bin, rawURL)
		cmd.Env = os.Environ()
		if err := cmd.Start(); err == nil {
			return
		}
	}
	fmt.Printf("warn: не удалось открыть URL в браузере: %s\n", rawURL)
}

// watchNotification слушает D-Bus: ActionInvoked → onAction; NotificationClosed → onClosed.
// onAction не вызывается при закрытии.
func watchNotification(id uint32, timeout time.Duration, onClosed, onAction func()) {
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	defer onClosed()

	if path, err := exec.LookPath("gdbus"); err == nil {
		if watchGdbus(ctx, path, id, onAction) {
			return
		}
	}
	if path, err := exec.LookPath("dbus-monitor"); err == nil {
		if watchDbusMonitor(ctx, path, id, onAction) {
			return
		}
	}
	<-ctx.Done()
}

func watchGdbus(ctx context.Context, gdbusPath string, id uint32, onAction func()) bool {
	// object-path обязателен: иначе на Fly сигналы часто не видны.
	cmd := exec.CommandContext(ctx, gdbusPath,
		"monitor", "--session",
		"--dest", "org.freedesktop.Notifications",
		"--object-path", "/org/freedesktop/Notifications",
	)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return false
	}
	cmd.Stderr = io.Discard
	if err := cmd.Start(); err != nil {
		return false
	}
	defer func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}()

	scanner := bufio.NewScanner(stdout)
	scanner.Buffer(make([]byte, 0, 64*1024), 1024*1024)
	for scanner.Scan() {
		select {
		case <-ctx.Done():
			return false
		default:
		}
		line := scanner.Text()
		if !strings.Contains(line, "org.freedesktop.Notifications.") {
			continue
		}
		if !containsNotificationID(line, id) {
			continue
		}
		switch {
		case strings.Contains(line, "ActionInvoked"):
			onAction()
		case strings.Contains(line, "NotificationClosed"):
			return true
		}
	}
	return false
}

func watchDbusMonitor(ctx context.Context, dbusMonitorPath string, id uint32, onAction func()) bool {
	cmd := exec.CommandContext(ctx, dbusMonitorPath, "--session",
		"interface='org.freedesktop.Notifications',path='/org/freedesktop/Notifications'")
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return false
	}
	cmd.Stderr = io.Discard
	if err := cmd.Start(); err != nil {
		return false
	}
	defer func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}()

	scanner := bufio.NewScanner(stdout)
	scanner.Buffer(make([]byte, 0, 64*1024), 1024*1024)
	wantID := fmt.Sprintf("uint32 %d", id)
	var member string
	var buf []string
	flush := func() bool {
		chunk := strings.Join(buf, "\n")
		buf = buf[:0]
		if member == "" || !strings.Contains(chunk, wantID) {
			member = ""
			return false
		}
		switch member {
		case "ActionInvoked":
			onAction()
			member = ""
			return false
		case "NotificationClosed":
			member = ""
			return true
		}
		member = ""
		return false
	}
	for scanner.Scan() {
		select {
		case <-ctx.Done():
			return false
		default:
		}
		line := scanner.Text()
		if strings.HasPrefix(strings.TrimSpace(line), "signal") {
			if flush() {
				return true
			}
			member = ""
			buf = []string{line}
			if strings.Contains(line, "member=ActionInvoked") {
				member = "ActionInvoked"
			} else if strings.Contains(line, "member=NotificationClosed") {
				member = "NotificationClosed"
			}
			continue
		}
		if member != "" {
			buf = append(buf, line)
			if member == "NotificationClosed" && strings.Contains(line, wantID) {
				return flush()
			}
			if member == "ActionInvoked" && strings.Contains(line, wantID) {
				_ = flush()
			}
		}
	}
	return false
}

func containsNotificationID(text string, id uint32) bool {
	idStr := strconv.FormatUint(uint64(id), 10)
	return strings.Contains(text, "uint32 "+idStr) ||
		strings.Contains(text, "("+idStr+",") ||
		strings.Contains(text, " "+idStr+",") ||
		strings.Contains(text, ","+idStr+")") ||
		strings.Contains(text, " "+idStr+")")
}
