//go:build linux && cgo

package notify

/*
#cgo pkg-config: gtk+-3.0 fontconfig webkit2gtk-4.0 x11
#include "gtk_toast.h"
#include <stdlib.h>
*/
import "C"

import (
	"fmt"
	"sync"
	"unsafe"
)

var (
	gtkOnce sync.Once
	gtkErr  error

	cbMu    sync.Mutex
	cbs     = map[uintptr]func(){}
	handles = map[uintptr]*uintptr{} // не дать GC собрать id, пока окно открыто
	cbSeq   uintptr
)

//export ogGoToastClosed
func ogGoToastClosed(id unsafe.Pointer) {
	handle := (*uintptr)(id)
	key := *handle
	cbMu.Lock()
	fn := cbs[key]
	delete(cbs, key)
	delete(handles, key)
	cbMu.Unlock()
	if fn == nil {
		return
	}
	// Нельзя блокировать GTK main loop: OnClosed делает HTTP Ack (таймаут до 15с).
	go fn()
}

// InitGUI готовит GTK. Вызывать один раз до MainLoop/Show.
func InitGUI() error {
	gtkOnce.Do(func() {
		if C.og_toast_init() != 0 {
			gtkErr = fmt.Errorf("не удалось инициализировать GTK/WebKit (проверьте DISPLAY, libgtk-3 и webkit2gtk)")
		}
	})
	return gtkErr
}

// MainLoop блокирует поток на GTK main loop.
func MainLoop() {
	C.og_toast_main()
}

// QuitMainLoop останавливает GTK main loop.
func QuitMainLoop() {
	C.og_toast_quit()
}

// Show открывает окно. Изображение не загружается ни на диск, ни в память агента.
func (s Sender) Show(p ShowParams) error {
	if err := InitGUI(); err != nil {
		return err
	}

	done := onceFunc(p.OnClosed)
	handle := new(uintptr)
	cbMu.Lock()
	cbSeq++
	key := cbSeq
	*handle = key
	cbs[key] = done
	handles[key] = handle
	cbMu.Unlock()

	cTitle := C.CString(p.Title)
	cBody := C.CString(p.Body)
	defer C.free(unsafe.Pointer(cTitle))
	defer C.free(unsafe.Pointer(cBody))

	var cURL *C.char
	if p.OpenURL != "" {
		cURL = C.CString(p.OpenURL)
		defer C.free(unsafe.Pointer(cURL))
	}

	urgent := C.int(0)
	if p.Urgent {
		urgent = 1
	}

	C.og_toast_show(cTitle, cBody, cURL, urgent, unsafe.Pointer(handle))
	return nil
}
