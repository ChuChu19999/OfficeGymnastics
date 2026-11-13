package notify

import "sync"

// Sender показывает нативное окно уведомления.
type Sender struct{}

// ShowParams — данные одного окна.
type ShowParams struct {
	Title    string
	Body     string
	OpenURL  string // если задан — кнопка открывает URL снаружи, окно не закрывает
	Urgent   bool
	OnClosed func()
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
