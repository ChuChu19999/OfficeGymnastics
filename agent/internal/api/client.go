package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"strings"
	"time"
)

// Client — HTTP-клиент к Office Notifications API.
type Client struct {
	BaseURL string
	Token   string
	HTTP    *http.Client
}

// DeliveryItem — одно уведомление к показу (webhook или pending из register).
type DeliveryItem struct {
	KindCode      string `json:"kind_code"`
	KindName      string `json:"kind_name"`
	DeliveryID    string `json:"delivery_id"`
	PayloadID     string `json:"payload_id"`
	Title         string `json:"title"`
	Body          string `json:"body"`
	ImageURL      string `json:"image_url"`
	ImageChecksum string `json:"image_checksum"`
	SlotAt        string `json:"slot_at"`
	Priority      string `json:"priority"`
}

// RegisterRequest — тело POST /api/v1/agents/register.
type RegisterRequest struct {
	Username        string   `json:"username"`
	Hostname        string   `json:"hostname"`
	CallbackBaseURL string   `json:"callback_base_url"`
	Kinds           []string `json:"kinds"`
}

// RegisterResponse — ответ register с pending.
type RegisterResponse struct {
	ID              string         `json:"id"`
	Username        string         `json:"username"`
	Hostname        string         `json:"hostname"`
	CallbackBaseURL string         `json:"callback_base_url"`
	Kinds           []string       `json:"kinds"`
	LastSeenAt      string         `json:"last_seen_at"`
	Pending         []DeliveryItem `json:"pending"`
	ServerTime      string         `json:"server_time"`
}

// New создаёт клиент с таймаутом.
// Proxy: nil — не использовать HTTP(S)_PROXY из окружения: до HAProxy/API
// агент ходит напрямую (как curl --noproxy '*'), иначе в контуре часто TLS timeout.
func New(baseURL, token string) *Client {
	transport := &http.Transport{
		Proxy: nil,
		DialContext: (&net.Dialer{
			Timeout:   10 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
		TLSHandshakeTimeout: 10 * time.Second,
	}
	return &Client{
		BaseURL: strings.TrimRight(baseURL, "/"),
		Token:   token,
		HTTP: &http.Client{
			Timeout:   15 * time.Second,
			Transport: transport,
		},
	}
}

func (c *Client) doJSON(method, path string, body any, out any) error {
	var reader io.Reader
	if body != nil {
		data, err := json.Marshal(body)
		if err != nil {
			return err
		}
		reader = bytes.NewReader(data)
	}
	httpReq, err := http.NewRequest(method, c.BaseURL+path, reader)
	if err != nil {
		return err
	}
	if body != nil {
		httpReq.Header.Set("Content-Type", "application/json")
	}
	if c.Token != "" {
		httpReq.Header.Set("X-Agent-Token", c.Token)
	}
	resp, err := c.HTTP.Do(httpReq)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}
	if resp.StatusCode >= 300 {
		return fmt.Errorf("%s %s HTTP %d: %s", method, path, resp.StatusCode, strings.TrimSpace(string(data)))
	}
	if out == nil || resp.StatusCode == http.StatusNoContent || len(data) == 0 {
		return nil
	}
	if err := json.Unmarshal(data, out); err != nil {
		return fmt.Errorf("разбор %s: %w", path, err)
	}
	return nil
}

// Register регистрирует callback агента и возвращает pending.
func (c *Client) Register(req RegisterRequest) (RegisterResponse, error) {
	var out RegisterResponse
	err := c.doJSON(http.MethodPost, "/api/v1/agents/register", req, &out)
	return out, err
}

// Unregister снимает регистрацию агента.
// lastSeenAt — из ответа register; сервер не удалит запись, если уже был более новый register.
func (c *Client) Unregister(username, hostname, lastSeenAt string) error {
	body := map[string]string{
		"username": username,
		"hostname": hostname,
	}
	if lastSeenAt != "" {
		body["last_seen_at"] = lastSeenAt
	}
	return c.doJSON(http.MethodPost, "/api/v1/agents/unregister", body, nil)
}

// Ack подтверждает закрытие/снятие доставки (после закрытия окна или дубля).
func (c *Client) Ack(deliveryIDs []string) error {
	if len(deliveryIDs) == 0 {
		return nil
	}
	return c.doJSON(http.MethodPost, "/api/v1/agents/ack", map[string]any{
		"delivery_ids": deliveryIDs,
	}, nil)
}

// DownloadImage скачивает изображение уведомления (относительный или абсолютный URL).
func (c *Client) DownloadImage(imageURL string) ([]byte, string, error) {
	url := imageURL
	if strings.HasPrefix(imageURL, "/") {
		url = c.BaseURL + imageURL
	}
	httpReq, err := http.NewRequest(http.MethodGet, url, nil)
	if err != nil {
		return nil, "", err
	}
	if c.Token != "" {
		httpReq.Header.Set("X-Agent-Token", c.Token)
	}
	resp, err := c.HTTP.Do(httpReq)
	if err != nil {
		return nil, "", err
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, "", err
	}
	if resp.StatusCode >= 300 {
		return nil, "", fmt.Errorf("image HTTP %d: %s", resp.StatusCode, strings.TrimSpace(string(data)))
	}
	return data, resp.Header.Get("Content-Type"), nil
}
