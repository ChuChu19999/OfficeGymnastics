package notify

import (
	"fmt"
	"sync"
)

// Gate блокирует повтор только для той же пары kind+payload, пока окно ещё открыто.
type Gate struct {
	mu   sync.Mutex
	open map[string]uint64
	seq  uint64
}

func key(kindCode, payloadID string) string {
	return fmt.Sprintf("%s\x00%s", kindCode, payloadID)
}

// TryBegin занимает слот для kind+payload. false — такой же уже открыт.
func (g *Gate) TryBegin(kindCode, payloadID string) (end func(), ok bool) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.open == nil {
		g.open = make(map[string]uint64)
	}
	k := key(kindCode, payloadID)
	if _, exists := g.open[k]; exists {
		return nil, false
	}
	g.seq++
	gen := g.seq
	g.open[k] = gen
	return func() { g.end(k, gen) }, true
}

func (g *Gate) end(k string, gen uint64) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.open == nil {
		return
	}
	if cur, ok := g.open[k]; ok && cur == gen {
		delete(g.open, k)
	}
}
