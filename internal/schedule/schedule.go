package schedule

import (
	"fmt"
	"time"

	"github.com/USER/OfficeGymnastics/internal/config"
	"github.com/USER/OfficeGymnastics/internal/state"
)

// Reason — причина срабатывания напоминания.
type Reason string

const (
	ReasonInterval Reason = "interval"
	ReasonFixed    Reason = "fixed"
	ReasonDeferred Reason = "deferred"
)

// Decision — результат проверки расписания.
type Decision struct {
	ShouldNotify bool
	Reason       Reason
	Detail       string
	Snap         state.Snapshot
}

// Engine считает, нужно ли показать уведомление в момент now.
type Engine struct {
	cfg config.Config
}

// New создаёт движок расписания.
func New(cfg config.Config) *Engine {
	return &Engine{cfg: cfg}
}

// Evaluate проверяет исключения, рабочее окно, интервал и фиксированные времена.
func (e *Engine) Evaluate(now time.Time, snap state.Snapshot) Decision {
	now = now.In(time.Local)
	dayKey := now.Format("2006-01-02")
	if snap.FiredFixedToday == nil {
		snap.FiredFixedToday = map[string]bool{}
	}
	if snap.LastFixedDay != dayKey {
		snap.LastFixedDay = dayKey
		snap.FiredFixedToday = map[string]bool{}
	}

	if blocked, why := e.isBlocked(now); blocked {
		return Decision{ShouldNotify: false, Detail: why, Snap: snap}
	}

	for _, clock := range e.cfg.FixedTimes {
		minutes, err := config.ParseClock(clock)
		if err != nil {
			continue
		}
		nowMinutes := now.Hour()*60 + now.Minute()
		if nowMinutes < minutes {
			continue
		}
		if snap.FiredFixedToday[clock] {
			continue
		}
		// Окно допуска после слота, чтобы тикер не промахнулся между проверками.
		graceMin := e.cfg.CheckEverySeconds / 60
		if e.cfg.CheckEverySeconds%60 != 0 {
			graceMin++
		}
		if graceMin < 1 {
			graceMin = 1
		}
		if graceMin < 3 {
			graceMin = 3
		}
		if nowMinutes-minutes > graceMin {
			snap.FiredFixedToday[clock] = true
			continue
		}
		snap.FiredFixedToday[clock] = true
		return Decision{
			ShouldNotify: true,
			Reason:       ReasonFixed,
			Detail:       "фиксированное время " + clock,
			Snap:         snap,
		}
	}

	if e.cfg.IntervalMinutes > 0 {
		last, ok := state.ParseTime(snap.LastIntervalAt)
		if !ok {
			// Первый запуск: запоминаем сейчас, первое напоминание — через интервал.
			snap.LastIntervalAt = state.FormatTime(now)
			return Decision{ShouldNotify: false, Detail: "интервал инициализирован", Snap: snap}
		}
		if now.Sub(last) >= time.Duration(e.cfg.IntervalMinutes)*time.Minute {
			snap.LastIntervalAt = state.FormatTime(now)
			return Decision{
				ShouldNotify: true,
				Reason:       ReasonInterval,
				Detail:       fmt.Sprintf("интервал %d мин", e.cfg.IntervalMinutes),
				Snap:         snap,
			}
		}
	}

	return Decision{ShouldNotify: false, Detail: "нет due-событий", Snap: snap}
}

// MarkDeferred сохраняет отложенное уведомление.
func MarkDeferred(snap state.Snapshot, now time.Time, reason Reason) state.Snapshot {
	snap.PendingAt = state.FormatTime(now)
	snap.PendingReason = string(reason)
	return snap
}

// ClearPending очищает отложенное уведомление.
func ClearPending(snap state.Snapshot) state.Snapshot {
	snap.PendingAt = ""
	snap.PendingReason = ""
	return snap
}

// PendingDue проверяет, нужно ли показать отложенное уведомление.
func (e *Engine) PendingDue(now time.Time, snap state.Snapshot) (bool, state.Snapshot, string) {
	pendingAt, ok := state.ParseTime(snap.PendingAt)
	if !ok {
		return false, snap, ""
	}
	if blocked, why := e.isBlocked(now); blocked {
		return false, snap, why
	}
	maxDefer := e.cfg.Session.MaxDeferMinutes
	if maxDefer <= 0 {
		maxDefer = 30
	}
	if now.Sub(pendingAt) > time.Duration(maxDefer)*time.Minute {
		snap = ClearPending(snap)
		return false, snap, "срок отложенного уведомления истёк"
	}
	return true, snap, "отложенное после разблокировки"
}

func (e *Engine) isBlocked(now time.Time) (bool, string) {
	if reason, ok := e.exceptionReason(now); ok {
		return true, "исключение: " + reason
	}
	if e.cfg.WorkdaysOnly {
		wd := now.Weekday()
		if wd == time.Saturday || wd == time.Sunday {
			return true, "выходной день"
		}
	}
	if e.cfg.WorkHours.Enabled {
		start, err1 := config.ParseClock(e.cfg.WorkHours.Start)
		end, err2 := config.ParseClock(e.cfg.WorkHours.End)
		if err1 == nil && err2 == nil {
			cur := now.Hour()*60 + now.Minute()
			if cur < start || cur >= end {
				return true, "вне рабочих часов"
			}
		}
	}
	return false, ""
}

func (e *Engine) exceptionReason(now time.Time) (string, bool) {
	day := time.Date(now.Year(), now.Month(), now.Day(), 0, 0, 0, 0, time.Local)
	for _, ex := range e.cfg.Exceptions {
		label := ex.Reason
		if label == "" {
			label = "без уведомлений"
		}
		if ex.Date != "" {
			d, err := time.ParseInLocation("2006-01-02", ex.Date, time.Local)
			if err == nil && sameDay(d, day) {
				return label, true
			}
			continue
		}
		from, err1 := time.ParseInLocation("2006-01-02", ex.DateFrom, time.Local)
		to, err2 := time.ParseInLocation("2006-01-02", ex.DateTo, time.Local)
		if err1 != nil || err2 != nil {
			continue
		}
		if !day.Before(from) && !day.After(to) {
			return label, true
		}
	}
	return "", false
}

func sameDay(a, b time.Time) bool {
	ay, am, ad := a.Date()
	by, bm, bd := b.Date()
	return ay == by && am == bm && ad == bd
}
