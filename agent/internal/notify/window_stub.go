//go:build !linux || !cgo

package notify

import "fmt"

// InitGUI на не-Linux / без CGO — заглушка для локального go vet.
func InitGUI() error {
	return fmt.Errorf("GTK-уведомления доступны только на Linux с CGO (сборка агента на Astra)")
}

// MainLoop на заглушке сразу возвращается.
func MainLoop() {}

// QuitMainLoop на заглушке ничего не делает.
func QuitMainLoop() {}

// Show на заглушке возвращает ошибку.
func (s Sender) Show(p ShowParams) error {
	return InitGUI()
}
