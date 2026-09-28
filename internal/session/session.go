package session

import (
	"bytes"
	"fmt"
	"os"
	"os/exec"
	"strconv"
	"strings"
)

// Status описывает состояние графической сессии пользователя.
type Status struct {
	HasDisplay bool
	Locked     bool
	KnownLock  bool // удалось ли определить блокировку
	Detail     string
}

// Inspect проверяет наличие дисплея и блокировку экрана без прав root.
func Inspect() Status {
	st := Status{
		HasDisplay: hasDisplay(),
	}
	locked, known, detail := detectLock()
	st.Locked = locked
	st.KnownLock = known
	st.Detail = detail
	return st
}

func hasDisplay() bool {
	return os.Getenv("DISPLAY") != "" || os.Getenv("WAYLAND_DISPLAY") != "" || os.Getenv("XDG_SESSION_TYPE") == "wayland"
}

func detectLock() (locked bool, known bool, detail string) {
	probes := []struct {
		dest   string
		path   string
		iface  string
		method string
	}{
		{"org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive"},
		{"org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive"},
		{"org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", "GetActive"},
		{"org.gnome.ScreenSaver", "/ScreenSaver", "org.gnome.ScreenSaver", "GetActive"},
		{"org.kde.screensaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive"},
	}

	for _, p := range probes {
		ok, value, err := callGetActive(p.dest, p.path, p.iface, p.method)
		if err != nil || !ok {
			continue
		}
		return value, true, fmt.Sprintf("%s GetActive=%v", p.dest, value)
	}

	if locked, known, detail := lockedHintViaLoginctl(); known {
		return locked, true, detail
	}
	return false, false, "статус блокировки недоступен"
}

func callGetActive(dest, path, iface, method string) (ok bool, active bool, err error) {
	if _, lookErr := exec.LookPath("gdbus"); lookErr == nil {
		cmd := exec.Command(
			"gdbus", "call", "--session",
			"--dest", dest,
			"--object-path", path,
			"--method", iface+"."+method,
		)
		out, runErr := cmd.CombinedOutput()
		if runErr != nil {
			return false, false, runErr
		}
		text := strings.TrimSpace(string(out))
		if strings.Contains(text, "true") {
			return true, true, nil
		}
		if strings.Contains(text, "false") {
			return true, false, nil
		}
		return false, false, fmt.Errorf("неожиданный ответ gdbus: %s", text)
	}

	if _, lookErr := exec.LookPath("dbus-send"); lookErr == nil {
		cmd := exec.Command(
			"dbus-send", "--session", "--print-reply",
			"--dest="+dest,
			path,
			iface+"."+method,
		)
		out, runErr := cmd.CombinedOutput()
		if runErr != nil {
			return false, false, runErr
		}
		lower := strings.ToLower(string(out))
		if strings.Contains(lower, "boolean true") {
			return true, true, nil
		}
		if strings.Contains(lower, "boolean false") {
			return true, false, nil
		}
		return false, false, fmt.Errorf("неожиданный ответ dbus-send")
	}

	if _, lookErr := exec.LookPath("qdbus"); lookErr == nil {
		cmd := exec.Command("qdbus", dest, path, iface+"."+method)
		out, runErr := cmd.CombinedOutput()
		if runErr != nil {
			return false, false, runErr
		}
		text := strings.TrimSpace(strings.ToLower(string(out)))
		switch text {
		case "true", "1":
			return true, true, nil
		case "false", "0":
			return true, false, nil
		}
		return false, false, fmt.Errorf("неожиданный ответ qdbus: %s", text)
	}

	return false, false, fmt.Errorf("нет gdbus/dbus-send/qdbus")
}

func lockedHintViaLoginctl() (locked bool, known bool, detail string) {
	if _, err := exec.LookPath("loginctl"); err != nil {
		return false, false, ""
	}
	sessionID := strings.TrimSpace(os.Getenv("XDG_SESSION_ID"))
	if sessionID == "" {
		out, err := exec.Command("loginctl", "list-sessions", "--no-legend").CombinedOutput()
		if err != nil {
			return false, false, ""
		}
		uid := strconv.Itoa(os.Getuid())
		for _, line := range strings.Split(string(out), "\n") {
			fields := strings.Fields(line)
			if len(fields) < 3 {
				continue
			}
			if fields[2] == uid || fields[1] == uid {
				sessionID = fields[0]
				break
			}
		}
	}
	if sessionID == "" {
		return false, false, ""
	}
	cmd := exec.Command("loginctl", "show-session", sessionID, "-p", "LockedHint", "--value")
	out, err := cmd.CombinedOutput()
	if err != nil {
		return false, false, ""
	}
	value := strings.TrimSpace(string(bytes.TrimSpace(out)))
	switch strings.ToLower(value) {
	case "yes", "true", "1":
		return true, true, "loginctl LockedHint=yes"
	case "no", "false", "0":
		return false, true, "loginctl LockedHint=no"
	default:
		return false, false, ""
	}
}
