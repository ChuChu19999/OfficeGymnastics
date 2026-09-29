package notify

import (
	"sync"
	"time"
)

// Gate не даёт показать следующее уведомление, пока не истекло время текущего.
// Закрытие окна пользователем раньше expire_seconds через notify-send не отслеживается —
// ориентир тот же, что --expire-time.
type Gate struct {
	mu    sync.Mutex
	until time.Time
}

// Busy сообщает, что предыдущее уведомление ещё считается открытым.
func (g *Gate) Busy() bool {
	g.mu.Lock()
	defer g.mu.Unlock()
	return time.Now().Before(g.until)
}

// Hold блокирует новые показы на duration после успешного Show.
func (g *Gate) Hold(duration time.Duration) {
	if duration <= 0 {
		return
	}
	g.mu.Lock()
	defer g.mu.Unlock()
	until := time.Now().Add(duration)
	if until.After(g.until) {
		g.until = until
	}
}
