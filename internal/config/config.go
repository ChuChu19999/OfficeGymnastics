package config

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// WorkHours — окно рабочего дня, в котором разрешены уведомления.
type WorkHours struct {
	Enabled bool   `json:"enabled"`
	Start   string `json:"start"` // HH:MM
	End     string `json:"end"`   // HH:MM
}

// Exception — день или диапазон дат без уведомлений.
type Exception struct {
	Date     string `json:"date,omitempty"`      // YYYY-MM-DD
	DateFrom string `json:"date_from,omitempty"` // YYYY-MM-DD
	DateTo   string `json:"date_to,omitempty"`   // YYYY-MM-DD
	Reason   string `json:"reason,omitempty"`
}

// SessionPolicy — поведение при блокировке экрана и отсутствии дисплея.
type SessionPolicy struct {
	RequireDisplay  bool `json:"require_display"`
	SkipWhenLocked  bool `json:"skip_when_locked"`
	DeferWhenLocked bool `json:"defer_when_locked"`
	MaxDeferMinutes int  `json:"max_defer_minutes"`
	RequireUnlocked bool `json:"require_unlocked"`
}

// Config — пользовательские настройки напоминаний.
type Config struct {
	Title             string        `json:"title"`
	Message           string        `json:"message"`
	ExpireSeconds     int           `json:"expire_seconds"`
	CheckEverySeconds int           `json:"check_every_seconds"`
	IntervalMinutes   int           `json:"interval_minutes"`
	FixedTimes        []string      `json:"fixed_times"`
	WorkdaysOnly      bool          `json:"workdays_only"`
	WorkHours         WorkHours     `json:"work_hours"`
	Exceptions        []Exception   `json:"exceptions"`
	Session           SessionPolicy `json:"session"`
	StateFile         string        `json:"state_file"`
}

// Default возвращает настройки по умолчанию.
func Default() Config {
	return Config{
		Title:             "Производственная гимнастика",
		Message:           "Пора сделать производственную гимнастику!",
		ExpireSeconds:     15,
		CheckEverySeconds: 20,
		IntervalMinutes:   60,
		FixedTimes:        []string{"10:00", "12:30", "15:00", "17:00"},
		WorkdaysOnly:      true,
		WorkHours: WorkHours{
			Enabled: true,
			Start:   "09:00",
			End:     "18:00",
		},
		Exceptions: nil,
		Session: SessionPolicy{
			RequireDisplay:  true,
			SkipWhenLocked:  true,
			DeferWhenLocked: true,
			MaxDeferMinutes: 30,
			RequireUnlocked: true,
		},
		StateFile: "data/state.json",
	}
}

// Load читает JSON-конфиг; при отсутствии файла сохраняет шаблон по умолчанию.
func Load(path string) (Config, error) {
	cfg := Default()
	data, err := os.ReadFile(path)
	if err != nil {
		if !os.IsNotExist(err) {
			return cfg, fmt.Errorf("чтение конфига: %w", err)
		}
		if err := Save(path, cfg); err != nil {
			return cfg, fmt.Errorf("создание конфига по умолчанию: %w", err)
		}
		return cfg, nil
	}
	if err := json.Unmarshal(data, &cfg); err != nil {
		return cfg, fmt.Errorf("разбор конфига: %w", err)
	}
	if err := cfg.Validate(); err != nil {
		return cfg, err
	}
	return cfg, nil
}

// Save записывает конфиг в JSON с отступами.
func Save(path string, cfg Config) error {
	dir := filepath.Dir(path)
	if dir != "" && dir != "." {
		if err := os.MkdirAll(dir, 0o755); err != nil {
			return err
		}
	}
	data, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(data, '\n'), 0o644)
}

// Validate проверяет формат полей расписания.
func (c Config) Validate() error {
	if c.CheckEverySeconds <= 0 {
		return fmt.Errorf("check_every_seconds должен быть > 0")
	}
	if c.IntervalMinutes < 0 {
		return fmt.Errorf("interval_minutes не может быть отрицательным")
	}
	if c.IntervalMinutes == 0 && len(c.FixedTimes) == 0 {
		return fmt.Errorf("нужно задать interval_minutes > 0 и/или fixed_times")
	}
	for _, t := range c.FixedTimes {
		if _, err := ParseClock(t); err != nil {
			return fmt.Errorf("fixed_times %q: %w", t, err)
		}
	}
	if c.WorkHours.Enabled {
		if _, err := ParseClock(c.WorkHours.Start); err != nil {
			return fmt.Errorf("work_hours.start: %w", err)
		}
		if _, err := ParseClock(c.WorkHours.End); err != nil {
			return fmt.Errorf("work_hours.end: %w", err)
		}
	}
	for i, ex := range c.Exceptions {
		if ex.Date != "" {
			if _, err := time.ParseInLocation("2006-01-02", ex.Date, time.Local); err != nil {
				return fmt.Errorf("exceptions[%d].date: %w", i, err)
			}
			continue
		}
		if ex.DateFrom == "" || ex.DateTo == "" {
			return fmt.Errorf("exceptions[%d]: укажите date или date_from+date_to", i)
		}
		from, err := time.ParseInLocation("2006-01-02", ex.DateFrom, time.Local)
		if err != nil {
			return fmt.Errorf("exceptions[%d].date_from: %w", i, err)
		}
		to, err := time.ParseInLocation("2006-01-02", ex.DateTo, time.Local)
		if err != nil {
			return fmt.Errorf("exceptions[%d].date_to: %w", i, err)
		}
		if to.Before(from) {
			return fmt.Errorf("exceptions[%d]: date_to раньше date_from", i)
		}
	}
	if c.Session.MaxDeferMinutes < 0 {
		return fmt.Errorf("max_defer_minutes не может быть отрицательным")
	}
	if c.ExpireSeconds <= 0 {
		return fmt.Errorf("expire_seconds должен быть > 0")
	}
	if strings.TrimSpace(c.Title) == "" {
		return fmt.Errorf("title не должен быть пустым")
	}
	if strings.TrimSpace(c.Message) == "" {
		return fmt.Errorf("message не должен быть пустым")
	}
	return nil
}

// ParseClock разбирает время HH:MM в минуты от полуночи.
func ParseClock(value string) (int, error) {
	t, err := time.Parse("15:04", strings.TrimSpace(value))
	if err != nil {
		return 0, fmt.Errorf("ожидается HH:MM")
	}
	return t.Hour()*60 + t.Minute(), nil
}
