package notify

import (
	"sync"
)

// Gate блокирует повтор только для того же payload_id, пока окно ещё открыто.
type Gate struct {
	mu   sync.Mutex
	open map[string]gateSlot
	seq  uint64
}

type gateSlot struct {
	gen        uint64
	deliveryID string
}

// TryBegin занимает слот для payload_id.
// ok=false и sameDelivery=true — на экране уже эта же доставка (повторный push, Ack не нужен).
// ok=false и sameDelivery=false — другая доставка того же уведомления (лишняя строка → Ack без второго окна).
func (g *Gate) TryBegin(payloadID, deliveryID string) (end func(), ok bool, sameDelivery bool) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.open == nil {
		g.open = make(map[string]gateSlot)
	}
	k := payloadID
	if cur, exists := g.open[k]; exists {
		return nil, false, cur.deliveryID == deliveryID && deliveryID != ""
	}
	g.seq++
	gen := g.seq
	g.open[k] = gateSlot{gen: gen, deliveryID: deliveryID}
	return func() { g.end(k, gen) }, true, false
}

func (g *Gate) end(k string, gen uint64) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.open == nil {
		return
	}
	if cur, ok := g.open[k]; ok && cur.gen == gen {
		delete(g.open, k)
	}
}
