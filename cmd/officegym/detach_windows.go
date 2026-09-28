//go:build !unix

package main

import "fmt"

func detach(path string, args []string) error {
	return fmt.Errorf("фоновый запуск поддерживается только на Linux (Astra)")
}
