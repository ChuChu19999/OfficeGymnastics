package config

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"os"
	"strings"
)

//go:embed default.json
var embeddedDefault []byte

// SessionPolicy — поведение при блокировке экрана и отсутствии дисплея.
type SessionPolicy struct {
	RequireDisplay  bool `json:"require_display"`
	SkipWhenLocked  bool `json:"skip_when_locked"`
	RequireUnlocked bool `json:"require_unlocked"`
}

// Config — настройки агента (вшиваются в бинарник; расписание и уведомления — на сервере).
type Config struct {
	APIBaseURL             string        `json:"api_base_url"`
	AgentToken             string        `json:"agent_token"`
	Kinds                  []string      `json:"kinds"`
	ListenHost             string        `json:"listen_host"`
	ListenPort             int           `json:"listen_port"`
	ReregisterEverySeconds int           `json:"reregister_every_seconds"`
	ExpireSeconds          int           `json:"expire_seconds"`
	Session                SessionPolicy `json:"session"`
}

// LoadEmbedded читает конфиг, встроенный в программу при сборке.
func LoadEmbedded() (Config, error) {
	return parse(embeddedDefault)
}

// LoadFile читает внешний JSON (только для отладки).
func LoadFile(path string) (Config, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return Config{}, fmt.Errorf("чтение конфига: %w", err)
	}
	return parse(data)
}

func parse(data []byte) (Config, error) {
	var cfg Config
	if err := json.Unmarshal(data, &cfg); err != nil {
		return cfg, fmt.Errorf("разбор конфига: %w", err)
	}
	if err := cfg.Validate(); err != nil {
		return cfg, err
	}
	return cfg, nil
}

// Validate проверяет обязательные поля агента.
func (c Config) Validate() error {
	if strings.TrimSpace(c.APIBaseURL) == "" {
		return fmt.Errorf("api_base_url не должен быть пустым")
	}
	if c.ExpireSeconds < 0 {
		return fmt.Errorf("expire_seconds должен быть >= 0 (0 — до закрытия пользователем)")
	}
	if c.ListenPort <= 0 || c.ListenPort > 65535 {
		return fmt.Errorf("listen_port должен быть в диапазоне 1..65535")
	}
	if c.ReregisterEverySeconds <= 0 {
		return fmt.Errorf("reregister_every_seconds должен быть > 0")
	}
	return nil
}

// ListenAddr возвращает host:port для HTTP-приёмника webhook.
func (c Config) ListenAddr() string {
	host := strings.TrimSpace(c.ListenHost)
	if host == "" {
		host = "0.0.0.0"
	}
	return fmt.Sprintf("%s:%d", host, c.ListenPort)
}
