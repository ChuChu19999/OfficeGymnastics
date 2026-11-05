package webhook

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"sync"

	"git.gd-urengpy.gazprom.ru/ORIV/OfficeNotifications/internal/api"
)

// NotifyHandler обрабатывает POST /v1/notify от backend.
type NotifyHandler struct {
	Token   string
	OnItem  func(api.DeliveryItem) error
	seenMu  sync.Mutex
	seenIDs map[string]struct{}
}

// NewNotifyHandler создаёт обработчик webhook с идемпотентностью по delivery_id.
func NewNotifyHandler(token string, onItem func(api.DeliveryItem) error) *NotifyHandler {
	return &NotifyHandler{
		Token:   token,
		OnItem:  onItem,
		seenIDs: make(map[string]struct{}),
	}
}

func (h *NotifyHandler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	if h.Token != "" {
		got := r.Header.Get("X-Agent-Token")
		if got != h.Token {
			http.Error(w, "forbidden", http.StatusForbidden)
			return
		}
	}
	body, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
	if err != nil {
		http.Error(w, "bad body", http.StatusBadRequest)
		return
	}
	var item api.DeliveryItem
	if err := json.Unmarshal(body, &item); err != nil {
		http.Error(w, "invalid json", http.StatusBadRequest)
		return
	}
	if item.DeliveryID == "" {
		http.Error(w, "delivery_id required", http.StatusBadRequest)
		return
	}
	if h.alreadySeen(item.DeliveryID) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"duplicate"}`))
		return
	}
	if err := h.OnItem(item); err != nil {
		http.Error(w, err.Error(), http.StatusServiceUnavailable)
		return
	}
	h.markSeen(item.DeliveryID)
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte(`{"status":"ok"}`))
}

func (h *NotifyHandler) alreadySeen(id string) bool {
	h.seenMu.Lock()
	defer h.seenMu.Unlock()
	_, ok := h.seenIDs[id]
	return ok
}

func (h *NotifyHandler) markSeen(id string) {
	h.seenMu.Lock()
	defer h.seenMu.Unlock()
	h.seenIDs[id] = struct{}{}
	// Простой лимит памяти: при разрастании сбрасываем набор.
	if len(h.seenIDs) > 5000 {
		h.seenIDs = map[string]struct{}{id: {}}
	}
}

// ListenAndServe поднимает HTTP-сервер webhook.
func ListenAndServe(addr string, handler http.Handler) error {
	mux := http.NewServeMux()
	mux.Handle("/v1/notify", handler)
	mux.HandleFunc("/health", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok"))
	})
	fmt.Printf("webhook listening on %s\n", addr)
	return http.ListenAndServe(addr, mux)
}
