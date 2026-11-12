package notify

import (
	"embed"
	"fmt"
	"os"
	"path/filepath"
	"sync"
)

//go:embed icons/*.svg
var iconFS embed.FS

var (
	iconOnce sync.Once
	iconDir  string
	iconErr  error
)

// ensureIcons раскладывает встроенные SVG во временный каталог для --icon.
func ensureIcons() (dir string, err error) {
	iconOnce.Do(func() {
		base := filepath.Join(os.TempDir(), "officenotifications-icons")
		if mkErr := os.MkdirAll(base, 0o755); mkErr != nil {
			iconErr = mkErr
			return
		}
		for _, name := range []string{"normal.svg", "urgent.svg"} {
			data, readErr := iconFS.ReadFile("icons/" + name)
			if readErr != nil {
				iconErr = readErr
				return
			}
			dst := filepath.Join(base, name)
			if writeErr := os.WriteFile(dst, data, 0o644); writeErr != nil {
				iconErr = writeErr
				return
			}
		}
		iconDir = base
	})
	return iconDir, iconErr
}

func iconForPriority(urgent bool) string {
	dir, err := ensureIcons()
	if err != nil || dir == "" {
		fmt.Printf("warn: иконки уведомлений недоступны: %v\n", err)
		return ""
	}
	name := "normal.svg"
	if urgent {
		name = "urgent.svg"
	}
	return filepath.Join(dir, name)
}
