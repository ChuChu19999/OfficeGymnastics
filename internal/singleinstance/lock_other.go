//go:build !unix

package singleinstance

import (
	"fmt"
	"os"
	"path/filepath"
)

// Lock удерживает эксклюзивную блокировку файла процесса.
type Lock struct {
	file *os.File
	path string
}

// Acquire создаёт lock-файл через O_EXCL (резервный вариант вне Unix).
func Acquire(lockPath string) (*Lock, error) {
	if err := os.MkdirAll(filepath.Dir(lockPath), 0o755); err != nil {
		return nil, err
	}
	f, err := os.OpenFile(lockPath, os.O_CREATE|os.O_EXCL|os.O_RDWR, 0o644)
	if err != nil {
		return nil, fmt.Errorf("уже запущен другой экземпляр OfficeGymnastics")
	}
	_, _ = fmt.Fprintf(f, "%d\n", os.Getpid())
	return &Lock{file: f, path: lockPath}, nil
}

// Release снимает блокировку.
func (l *Lock) Release() {
	if l == nil {
		return
	}
	if l.file != nil {
		_ = l.file.Close()
		l.file = nil
	}
	if l.path != "" {
		_ = os.Remove(l.path)
	}
}
