//go:build unix

package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
)

func detach(path string, args []string) error {
	cmd := exec.Command(path, args...)
	cmd.Env = append(os.Environ(), daemonEnv+"=1")
	cmd.Dir = filepath.Dir(path)
	cmd.Stdin = nil
	cmd.Stdout = nil
	cmd.Stderr = nil
	cmd.SysProcAttr = &syscall.SysProcAttr{Setsid: true}
	if err := cmd.Start(); err != nil {
		return err
	}
	fmt.Println("Office Gymnastics запущена в фоне и добавлена в автозапуск")
	return nil
}
