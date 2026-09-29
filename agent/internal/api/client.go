package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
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

// TickRequest — тело POST /api/v1/agent/tick.
type TickRequest struct {
	Username string   `json:"username"`
	Hostname string   `json:"hostname"`
	Kinds    []string `json:"kinds"`
}

// DeliveryItem — одно уведомление к показу.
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
}

// TickResponse — ответ tick.
type TickResponse struct {
	Items      []DeliveryItem `json:"items"`
	ServerTime string         `json:"server_time"`
}

// New создаёт клиент с таймаутом.
func New(baseURL, token string) *Client {
	return &Client{
		BaseURL: strings.TrimRight(baseURL, "/"),
		Token:   token,
		HTTP:    &http.Client{Timeout: 15 * time.Second},
	}
}

// Tick запрашивает уведомления для текущего пользователя/хоста.
func (c *Client) Tick(req TickRequest) (TickResponse, error) {
	var out TickResponse
	body, err := json.Marshal(req)
	if err != nil {
		return out, err
	}
	httpReq, err := http.NewRequest(http.MethodPost, c.BaseURL+"/api/v1/agent/tick", bytes.NewReader(body))
	if err != nil {
		return out, err
	}
	httpReq.Header.Set("Content-Type", "application/json")
	if c.Token != "" {
		httpReq.Header.Set("X-Agent-Token", c.Token)
	}
	resp, err := c.HTTP.Do(httpReq)
	if err != nil {
		return out, err
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(resp.Body)
	if err != nil {
		return out, err
	}
	if resp.StatusCode >= 300 {
		return out, fmt.Errorf("tick HTTP %d: %s", resp.StatusCode, strings.TrimSpace(string(data)))
	}
	if err := json.Unmarshal(data, &out); err != nil {
		return out, fmt.Errorf("разбор tick: %w", err)
	}
	return out, nil
}

// DownloadImage скачивает картинку payload (относительный или абсолютный URL).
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
