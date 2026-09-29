package notify

import (
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"
)

// Sender показывает desktop-уведомление средствами Astra Linux / Fly.
type Sender struct {
	ExpireSeconds int
}

// Show сначала пробует notify-send (D-Bus), затем fly-dialog (Qt/X11).
// imagePath — локальный файл иконки/картинки (может быть пустым).
func (s Sender) Show(title, message, imagePath string) error {
	expire := s.ExpireSeconds
	if expire <= 0 {
		expire = 15
	}
	var errs []string
	if err := s.notifySend(title, message, imagePath, expire); err == nil {
		return nil
	} else {
		errs = append(errs, "notify-send: "+err.Error())
	}
	if err := s.flyDialog(message, expire); err == nil {
		return nil
	} else {
		errs = append(errs, "fly-dialog: "+err.Error())
	}
	return fmt.Errorf("не удалось показать уведомление: %s", strings.Join(errs, "; "))
}

func (s Sender) flyDialog(message string, expireSec int) error {
	path, err := exec.LookPath("fly-dialog")
	if err != nil {
		return err
	}
	cmd := exec.Command(path, "--passivepopup", message, fmt.Sprintf("%d", expireSec))
	cmd.Env = os.Environ()
	out, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("%w (%s)", err, strings.TrimSpace(string(out)))
	}
	return nil
}

func (s Sender) notifySend(title, message, imagePath string, expireSec int) error {
	path, err := exec.LookPath("notify-send")
	if err != nil {
		return err
	}
	args := []string{
		"--app-name=OfficeGymnastics",
		"--urgency=normal",
		fmt.Sprintf("--expire-time=%d", expireSec*1000),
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
	time.Sleep(50 * time.Millisecond)
	return nil
}
