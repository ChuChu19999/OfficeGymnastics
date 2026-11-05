package imagecache

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"os"
	"path/filepath"
)

// Dir возвращает каталог кэша изображений.
func Dir() (string, error) {
	base, err := os.UserCacheDir()
	if err != nil || base == "" {
		base = os.TempDir()
	}
	dir := filepath.Join(base, "officenotifications", "images")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	return dir, nil
}

// Clear удаляет все файлы кэша изображений (каталог создаётся заново пустым).
func Clear() error {
	base, err := os.UserCacheDir()
	if err != nil || base == "" {
		base = os.TempDir()
	}
	// Старое имя каталога после переименования продукта.
	_ = os.RemoveAll(filepath.Join(base, "officegymnastics", "images"))
	dir := filepath.Join(base, "officenotifications", "images")
	if err := os.RemoveAll(dir); err != nil {
		return fmt.Errorf("очистка кэша изображений: %w", err)
	}
	return os.MkdirAll(dir, 0o755)
}

// Ensure сохраняет байты по checksum и возвращает путь к файлу.
func Ensure(checksum string, data []byte, contentType string) (string, error) {
	if checksum == "" {
		sum := sha256.Sum256(data)
		checksum = hex.EncodeToString(sum[:])
	}
	ext := ".bin"
	switch contentType {
	case "image/png":
		ext = ".png"
	case "image/jpeg", "image/jpg":
		ext = ".jpg"
	case "image/webp":
		ext = ".webp"
	case "image/gif":
		ext = ".gif"
	}
	dir, err := Dir()
	if err != nil {
		return "", err
	}
	path := filepath.Join(dir, checksum+ext)
	if _, err := os.Stat(path); err == nil {
		return path, nil
	}
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, data, 0o644); err != nil {
		return "", err
	}
	if err := os.Rename(tmp, path); err != nil {
		_ = os.Remove(tmp)
		return "", fmt.Errorf("кэш изображения: %w", err)
	}
	return path, nil
}
