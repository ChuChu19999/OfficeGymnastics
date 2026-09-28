package state

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"time"
)

// Snapshot — сохранённые метки срабатываний и отложенного уведомления.
type Snapshot struct {
	LastIntervalAt  string          `json:"last_interval_at,omitempty"`
	LastFixedDay    string          `json:"last_fixed_day,omitempty"`
	FiredFixedToday map[string]bool `json:"fired_fixed_today,omitempty"`
	PendingAt       string          `json:"pending_at,omitempty"`
	PendingReason   string          `json:"pending_reason,omitempty"`
}

// Store читает и пишет JSON-состояние рядом с бинарником.
type Store struct {
	path string
}

// Open создаёт хранилище состояния.
func Open(path string) *Store {
	return &Store{path: path}
}

// Load загружает состояние; при отсутствии файла возвращает пустой снимок.
func (s *Store) Load() (Snapshot, error) {
	var snap Snapshot
	data, err := os.ReadFile(s.path)
	if err != nil {
		if os.IsNotExist(err) {
			snap.FiredFixedToday = map[string]bool{}
			return snap, nil
		}
		return snap, err
	}
	if err := json.Unmarshal(data, &snap); err != nil {
		return snap, fmt.Errorf("разбор state: %w", err)
	}
	if snap.FiredFixedToday == nil {
		snap.FiredFixedToday = map[string]bool{}
	}
	return snap, nil
}

// Save сохраняет состояние на диск.
func (s *Store) Save(snap Snapshot) error {
	if err := os.MkdirAll(filepath.Dir(s.path), 0o755); err != nil {
		return err
	}
	data, err := json.MarshalIndent(snap, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(s.path, append(data, '\n'), 0o644)
}

// ParseTime разбирает RFC3339 или пустую строку.
func ParseTime(value string) (time.Time, bool) {
	if value == "" {
		return time.Time{}, false
	}
	t, err := time.Parse(time.RFC3339, value)
	if err != nil {
		return time.Time{}, false
	}
	return t.In(time.Local), true
}

// FormatTime сериализует время в RFC3339.
func FormatTime(t time.Time) string {
	return t.In(time.Local).Format(time.RFC3339)
}
