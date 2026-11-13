//go:build linux && cgo

#include "gtk_toast.h"

#include <fontconfig/fontconfig.h>
#include <gtk/gtk.h>
#include <string.h>

typedef struct {
	char *title;
	char *body;
	char *open_url;
	int urgent;
	void *closed_id;
} OgToastRequest;

typedef struct {
	GtkWidget *card;
	char *open_url;
	void *closed_id;
	int *closed_flag;
} OgToastCard;

/* Один хост на все уведомления: вертикальная стопка + скролл при переполнении. */
static struct {
	GtkWidget *window;
	GtkWidget *scroll;
	GtkWidget *list;
	int card_count;
} g_host;

static void free_request(OgToastRequest *req) {
	if (req == NULL) {
		return;
	}
	g_free(req->title);
	g_free(req->body);
	g_free(req->open_url);
	g_free(req);
}

static void finish_close(OgToastCard *state) {
	if (state == NULL || state->closed_flag == NULL || *(state->closed_flag)) {
		return;
	}
	*(state->closed_flag) = 1;
	ogGoToastClosed(state->closed_id);
}

static void host_clear_if_empty(void);
static void host_relayout(void);

static gboolean host_relayout_idle(gpointer data) {
	(void)data;
	if (g_host.window != NULL) {
		host_relayout();
	}
	return G_SOURCE_REMOVE;
}

static void on_card_destroy(GtkWidget *widget, gpointer user_data) {
	OgToastCard *state = (OgToastCard *)user_data;
	(void)widget;
	finish_close(state);
	if (g_host.card_count > 0) {
		g_host.card_count--;
	}
	if (state != NULL) {
		g_free(state->open_url);
		g_free(state->closed_flag);
		g_free(state);
	}
	host_clear_if_empty();
	/* После destroy размер пересчитываем на idle — иначе окно «висит» со старой высотой. */
	if (g_host.window != NULL) {
		g_idle_add(host_relayout_idle, NULL);
	}
}

static void on_close_clicked(GtkButton *button, gpointer user_data) {
	OgToastCard *state = (OgToastCard *)user_data;
	(void)button;
	if (state != NULL && state->card != NULL) {
		gtk_widget_destroy(state->card);
	}
}

static void on_open_clicked(GtkButton *button, gpointer user_data) {
	OgToastCard *state = (OgToastCard *)user_data;
	(void)button;
	if (state == NULL || state->open_url == NULL || state->open_url[0] == '\0') {
		return;
	}
	GError *error = NULL;
	if (!g_app_info_launch_default_for_uri(state->open_url, NULL, &error)) {
		g_warning("не удалось открыть URL: %s", error != NULL ? error->message : "unknown");
		if (error != NULL) {
			g_error_free(error);
		}
	}
}

G_GNUC_BEGIN_IGNORE_DEPRECATIONS
static void set_bg(GtkWidget *widget, double r, double g, double b) {
	GdkRGBA color = {r, g, b, 1.0};
	gtk_widget_override_background_color(widget, GTK_STATE_FLAG_NORMAL, &color);
	gtk_widget_override_background_color(widget, GTK_STATE_FLAG_PRELIGHT, &color);
	gtk_widget_override_background_color(widget, GTK_STATE_FLAG_ACTIVE, &color);
}

static void set_fg(GtkWidget *widget, double r, double g, double b) {
	GdkRGBA color = {r, g, b, 1.0};
	gtk_widget_override_color(widget, GTK_STATE_FLAG_NORMAL, &color);
	gtk_widget_override_color(widget, GTK_STATE_FLAG_PRELIGHT, &color);
	gtk_widget_override_color(widget, GTK_STATE_FLAG_ACTIVE, &color);
}

static void set_font(GtkWidget *widget, const char *family, int size_pt, int bold) {
	PangoFontDescription *font = pango_font_description_new();
	pango_font_description_set_family(font, family);
	pango_font_description_set_size(font, size_pt * PANGO_SCALE);
	if (bold) {
		pango_font_description_set_weight(font, PANGO_WEIGHT_BOLD);
	}
	gtk_widget_override_font(widget, font);
	pango_font_description_free(font);
}
G_GNUC_END_IGNORE_DEPRECATIONS

static GtkWidget *make_panel(void) {
	GtkWidget *panel = gtk_event_box_new();
	gtk_event_box_set_visible_window(GTK_EVENT_BOX(panel), TRUE);
	return panel;
}

static void set_widget_cursor(GtkWidget *widget, GdkCursorType type) {
	GdkWindow *win = gtk_widget_get_window(widget);
	if (win == NULL) {
		return;
	}
	GdkCursor *cursor = gdk_cursor_new_for_display(gdk_window_get_display(win), type);
	if (cursor == NULL) {
		return;
	}
	gdk_window_set_cursor(win, cursor);
	g_object_unref(cursor);
}

static void clear_widget_cursor(GtkWidget *widget) {
	GdkWindow *win = gtk_widget_get_window(widget);
	if (win != NULL) {
		gdk_window_set_cursor(win, NULL);
	}
}

static gboolean on_hand_enter(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	(void)user_data;
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	set_widget_cursor(widget, GDK_HAND2);
	return FALSE;
}

static gboolean on_hand_leave(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	(void)user_data;
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	clear_widget_cursor(widget);
	return FALSE;
}

static void apply_hand_on_hover(GtkWidget *widget) {
	gtk_widget_add_events(widget, GDK_ENTER_NOTIFY_MASK | GDK_LEAVE_NOTIFY_MASK);
	g_signal_connect(widget, "enter-notify-event", G_CALLBACK(on_hand_enter), NULL);
	g_signal_connect(widget, "leave-notify-event", G_CALLBACK(on_hand_leave), NULL);
}

static void on_realize_default_cursor(GtkWidget *widget, gpointer user_data) {
	(void)user_data;
	set_widget_cursor(widget, GDK_LEFT_PTR);
}

static void apply_default_cursor(GtkWidget *widget) {
	if (gtk_widget_get_realized(widget)) {
		on_realize_default_cursor(widget, NULL);
	} else {
		g_signal_connect(widget, "realize", G_CALLBACK(on_realize_default_cursor), NULL);
	}
}

static gboolean on_close_chrome_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
	(void)user_data;
	const int hovered = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(widget), "hovered"));
	GtkAllocation alloc;
	gtk_widget_get_allocation(widget, &alloc);
	const double cx = alloc.width / 2.0;
	const double cy = alloc.height / 2.0;
	const double r = (alloc.width < alloc.height ? alloc.width : alloc.height) / 2.0 - 0.5;

	cairo_arc(cr, cx, cy, r, 0.0, 2.0 * G_PI);
	if (hovered) {
		cairo_set_source_rgb(cr, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
		cairo_fill_preserve(cr);
		cairo_set_source_rgb(cr, 1.0, 1.0, 1.0);
	} else {
		cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.22);
		cairo_fill_preserve(cr);
		cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.9);
	}
	cairo_set_line_width(cr, 1.2);
	cairo_stroke(cr);

	const double arm = r * 0.42;
	cairo_set_source_rgb(cr, 1.0, 1.0, 1.0);
	cairo_set_line_width(cr, 2.2);
	cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
	cairo_move_to(cr, cx - arm, cy - arm);
	cairo_line_to(cr, cx + arm, cy + arm);
	cairo_move_to(cr, cx + arm, cy - arm);
	cairo_line_to(cr, cx - arm, cy + arm);
	cairo_stroke(cr);
	return FALSE;
}

static gboolean on_close_enter(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	GtkWidget *draw = GTK_WIDGET(user_data);
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	set_widget_cursor(widget, GDK_HAND2);
	g_object_set_data(G_OBJECT(draw), "hovered", GINT_TO_POINTER(1));
	gtk_widget_queue_draw(draw);
	return FALSE;
}

static gboolean on_close_leave(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	GtkWidget *draw = GTK_WIDGET(user_data);
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	clear_widget_cursor(widget);
	g_object_set_data(G_OBJECT(draw), "hovered", GINT_TO_POINTER(0));
	gtk_widget_queue_draw(draw);
	return FALSE;
}

static void apply_open_fg(GtkWidget *btn, int urgent, int hovered) {
	if (urgent) {
		if (hovered) {
			set_fg(btn, 183.0 / 255.0, 28.0 / 255.0, 28.0 / 255.0);
		} else {
			set_fg(btn, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
		}
	} else if (hovered) {
		set_fg(btn, 0.0, 74.0 / 255.0, 119.0 / 255.0);
	} else {
		set_fg(btn, 0.0, 121.0 / 255.0, 194.0 / 255.0);
	}
}

static gboolean on_open_enter(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	(void)user_data;
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	const int urgent = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(widget), "urgent"));
	apply_open_fg(widget, urgent, 1);
	return FALSE;
}

static gboolean on_open_leave(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
	(void)user_data;
	if (event != NULL && event->detail == GDK_NOTIFY_INFERIOR) {
		return FALSE;
	}
	const int urgent = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(widget), "urgent"));
	apply_open_fg(widget, urgent, 0);
	return FALSE;
}

static GtkWidget *make_close_button(int urgent) {
	GtkWidget *btn = gtk_button_new();
	gtk_button_set_relief(GTK_BUTTON(btn), GTK_RELIEF_NONE);
	gtk_widget_set_focus_on_click(btn, FALSE);
	gtk_widget_set_can_focus(btn, FALSE);
	gtk_widget_set_valign(btn, GTK_ALIGN_CENTER);
	gtk_widget_set_size_request(btn, 28, 28);
	if (urgent) {
		set_bg(btn, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
	} else {
		set_bg(btn, 0.0, 121.0 / 255.0, 194.0 / 255.0);
	}

	GtkWidget *draw = gtk_drawing_area_new();
	gtk_widget_set_size_request(draw, 28, 28);
	gtk_widget_set_halign(draw, GTK_ALIGN_CENTER);
	gtk_widget_set_valign(draw, GTK_ALIGN_CENTER);
	g_object_set_data(G_OBJECT(draw), "hovered", GINT_TO_POINTER(0));
	g_signal_connect(draw, "draw", G_CALLBACK(on_close_chrome_draw), NULL);
	gtk_container_add(GTK_CONTAINER(btn), draw);

	gtk_widget_add_events(btn, GDK_ENTER_NOTIFY_MASK | GDK_LEAVE_NOTIFY_MASK | GDK_BUTTON_PRESS_MASK);
	g_signal_connect(btn, "enter-notify-event", G_CALLBACK(on_close_enter), draw);
	g_signal_connect(btn, "leave-notify-event", G_CALLBACK(on_close_leave), draw);
	return btn;
}

static gboolean on_status_icon_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
	const int urgent = GPOINTER_TO_INT(user_data);
	GtkAllocation alloc;
	gtk_widget_get_allocation(widget, &alloc);
	const double side = alloc.width < alloc.height ? alloc.width : alloc.height;
	const double scale = side / 64.0;
	cairo_translate(cr, (alloc.width - 64.0 * scale) / 2.0, (alloc.height - 64.0 * scale) / 2.0);
	cairo_scale(cr, scale, scale);

	cairo_move_to(cr, 32.0, 10.0);
	cairo_line_to(cr, 54.2, 52.3);
	cairo_line_to(cr, 9.8, 52.3);
	cairo_close_path(cr);
	cairo_set_source_rgb(cr, 1.0, 1.0, 1.0);
	cairo_fill(cr);

	if (urgent) {
		cairo_set_source_rgb(cr, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
	} else {
		cairo_set_source_rgb(cr, 0.0, 121.0 / 255.0, 194.0 / 255.0);
	}
	cairo_rectangle(cr, 29.0, 24.0, 6.0, 16.0);
	cairo_fill(cr);
	cairo_arc(cr, 32.0, 46.0, 3.5, 0.0, 2.0 * G_PI);
	cairo_fill(cr);
	return FALSE;
}

static GtkWidget *make_status_icon(int urgent) {
	GtkWidget *draw = gtk_drawing_area_new();
	gtk_widget_set_size_request(draw, 28, 28);
	gtk_widget_set_halign(draw, GTK_ALIGN_CENTER);
	gtk_widget_set_valign(draw, GTK_ALIGN_CENTER);
	g_signal_connect(draw, "draw", G_CALLBACK(on_status_icon_draw), GINT_TO_POINTER(urgent));
	return draw;
}

static gboolean get_monitor_geo(GtkWidget *widget, GdkRectangle *geo) {
	GdkDisplay *display = gtk_widget_get_display(widget);
	if (display == NULL) {
		return FALSE;
	}
	GdkMonitor *monitor = gdk_display_get_primary_monitor(display);
	if (monitor == NULL) {
		monitor = gdk_display_get_monitor(display, 0);
	}
	if (monitor == NULL) {
		return FALSE;
	}
	gdk_monitor_get_geometry(monitor, geo);
	return TRUE;
}

static gint max_stack_height(GtkWidget *widget) {
	GdkRectangle geo;
	if (!get_monitor_geo(widget, &geo)) {
		return 480;
	}
	/* Выше панели задач и с запасом сверху; не больше ~55% экрана. */
	const gint by_margin = geo.height - 64 - 48;
	const gint by_ratio = (gint)(geo.height * 0.55);
	gint max_h = by_margin < by_ratio ? by_margin : by_ratio;
	if (max_h < 160) {
		max_h = 160;
	}
	return max_h;
}

static const gint k_margin_x = 20;
static const gint k_margin_y = 64;  /* низ: выше панели Fly */
static const gint k_margin_top = 48;
static const gint k_stack_width = 340;

/* Нижний край окна всегда на margin_y от низа экрана — стопка растёт вверх. */
static void host_position_with_size(gint width, gint height) {
	if (g_host.window == NULL) {
		return;
	}
	GdkRectangle geo;
	if (!get_monitor_geo(g_host.window, &geo)) {
		return;
	}
	if (width <= 0) {
		width = k_stack_width;
	}
	if (height <= 0) {
		height = 1;
	}
	const gint bottom = geo.y + geo.height - k_margin_y;
	const gint min_top = geo.y + k_margin_top;
	if (bottom - height < min_top) {
		height = bottom - min_top;
		if (height < 1) {
			height = 1;
		}
	}
	gint x = geo.x + geo.width - width - k_margin_x;
	gint y = bottom - height;
	if (x < geo.x + k_margin_x) {
		x = geo.x + k_margin_x;
	}
	gtk_window_move(GTK_WINDOW(g_host.window), x, y);
}

static void host_scroll_to_bottom(void) {
	if (g_host.scroll == NULL) {
		return;
	}
	GtkAdjustment *adj = gtk_scrolled_window_get_vadjustment(GTK_SCROLLED_WINDOW(g_host.scroll));
	if (adj == NULL) {
		return;
	}
	const gdouble upper = gtk_adjustment_get_upper(adj);
	const gdouble page = gtk_adjustment_get_page_size(adj);
	gtk_adjustment_set_value(adj, upper > page ? upper - page : 0);
}

/* Высота карточки по ширине стопки: без for_width label wrap даёт заниженную высоту. */
static gint card_preferred_height(GtkWidget *card) {
	gint nat = 0;
	const gint width = k_stack_width - 10;
	gtk_widget_get_preferred_height_for_width(card, width, NULL, &nat);
	if (nat <= 0) {
		gtk_widget_get_preferred_height(card, NULL, &nat);
	}
	return nat > 0 ? nat : 0;
}

/* Высота по карточкам, не по allocation viewport — иначе после закрытий nat «залипает» на 55%. */
static gint list_content_height(GtkWidget *list) {
	if (list == NULL) {
		return 0;
	}
	const gint spacing = gtk_box_get_spacing(GTK_BOX(list));
	gint total = 0;
	gint visible = 0;
	GList *children = gtk_container_get_children(GTK_CONTAINER(list));
	for (GList *it = children; it != NULL; it = it->next) {
		GtkWidget *child = GTK_WIDGET(it->data);
		if (!gtk_widget_get_visible(child)) {
			continue;
		}
		total += card_preferred_height(child);
		visible++;
	}
	g_list_free(children);
	if (visible > 1) {
		total += spacing * (visible - 1);
	}
	return total;
}

static void host_relayout(void) {
	if (g_host.window == NULL || g_host.scroll == NULL || g_host.list == NULL) {
		return;
	}

	/* Сбросить жёсткую высоту, иначе после закрытия карточки окно не сжимается. */
	gtk_widget_set_size_request(g_host.scroll, k_stack_width, -1);
	gtk_widget_set_size_request(g_host.window, k_stack_width, -1);
	gtk_scrolled_window_set_min_content_height(GTK_SCROLLED_WINDOW(g_host.scroll), 0);
	gtk_widget_queue_resize(g_host.list);
	while (gtk_events_pending()) {
		gtk_main_iteration_do(FALSE);
	}

	gint nat = list_content_height(g_host.list);
	GdkRectangle geo;
	gint height = nat > 0 ? nat : 1;
	gint max_h = max_stack_height(g_host.window);
	if (get_monitor_geo(g_host.window, &geo)) {
		const gint available = geo.height - k_margin_y - k_margin_top;
		if (available > 0 && max_h > available) {
			max_h = available;
		}
	}
	const int need_scroll = height > max_h;
	if (need_scroll) {
		height = max_h;
	}

	/* Скролл только когда стопка реально выше потолка — не на одном коротком тосте. */
	gtk_scrolled_window_set_policy(
		GTK_SCROLLED_WINDOW(g_host.scroll),
		GTK_POLICY_NEVER,
		need_scroll ? GTK_POLICY_AUTOMATIC : GTK_POLICY_NEVER
	);
	gtk_scrolled_window_set_max_content_height(GTK_SCROLLED_WINDOW(g_host.scroll), max_h);
	gtk_widget_set_size_request(g_host.scroll, k_stack_width, height);
	gtk_widget_set_size_request(g_host.window, k_stack_width, height);
	gtk_window_resize(GTK_WINDOW(g_host.window), k_stack_width, height);
	while (gtk_events_pending()) {
		gtk_main_iteration_do(FALSE);
	}
	host_position_with_size(k_stack_width, height);
	if (need_scroll) {
		host_scroll_to_bottom();
	}
}

static void on_host_destroy(GtkWidget *widget, gpointer user_data) {
	(void)widget;
	(void)user_data;
	g_host.window = NULL;
	g_host.scroll = NULL;
	g_host.list = NULL;
	g_host.card_count = 0;
}

static void host_clear_if_empty(void) {
	if (g_host.window == NULL || g_host.card_count > 0) {
		return;
	}
	gtk_widget_destroy(g_host.window);
}

static void ensure_host(void) {
	if (g_host.window != NULL) {
		return;
	}

	GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
	gtk_window_set_title(GTK_WINDOW(window), "Сервис уведомлений");
	gtk_window_set_decorated(GTK_WINDOW(window), FALSE);
	gtk_window_set_keep_above(GTK_WINDOW(window), TRUE);
	gtk_window_set_skip_taskbar_hint(GTK_WINDOW(window), TRUE);
	gtk_window_set_skip_pager_hint(GTK_WINDOW(window), TRUE);
	gtk_window_set_resizable(GTK_WINDOW(window), FALSE);
	gtk_window_set_type_hint(GTK_WINDOW(window), GDK_WINDOW_TYPE_HINT_NOTIFICATION);
	gtk_widget_set_size_request(window, k_stack_width, -1);
	/* Фон панели чуть темнее карточек — между ними виден разрыв. */
	set_bg(window, 220.0 / 255.0, 230.0 / 255.0, 237.0 / 255.0);

	GtkWidget *scroll = gtk_scrolled_window_new(NULL, NULL);
	gtk_widget_set_name(scroll, "toast-stack-scroll");
	gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(scroll), GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
	gtk_scrolled_window_set_shadow_type(GTK_SCROLLED_WINDOW(scroll), GTK_SHADOW_NONE);
	/* Обычный скролл всегда на месте — overlay виден только при наведении. */
	gtk_scrolled_window_set_overlay_scrolling(GTK_SCROLLED_WINDOW(scroll), FALSE);
	gtk_scrolled_window_set_propagate_natural_width(GTK_SCROLLED_WINDOW(scroll), FALSE);
	gtk_scrolled_window_set_propagate_natural_height(GTK_SCROLLED_WINDOW(scroll), FALSE);
	gtk_scrolled_window_set_min_content_width(GTK_SCROLLED_WINDOW(scroll), k_stack_width);

	/* spacing = разрыв между карточками; valign END — стопка прижата к низу панели. */
	GtkWidget *list = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
	gtk_widget_set_valign(list, GTK_ALIGN_END);
	gtk_widget_set_halign(list, GTK_ALIGN_FILL);
	gtk_widget_set_vexpand(list, FALSE);
	gtk_widget_set_hexpand(list, FALSE);
	gtk_container_add(GTK_CONTAINER(scroll), list);
	gtk_container_add(GTK_CONTAINER(window), scroll);

	g_signal_connect(window, "destroy", G_CALLBACK(on_host_destroy), NULL);
	apply_default_cursor(window);

	g_host.window = window;
	g_host.scroll = scroll;
	g_host.list = list;
	g_host.card_count = 0;
}

static GtkWidget *build_card(OgToastRequest *req, OgToastCard *state) {
	const int urgent = req->urgent ? 1 : 0;

	/* Рамка 1px цветом шапки через border-width контейнера. */
	GtkWidget *frame = make_panel();
	if (urgent) {
		set_bg(frame, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
	} else {
		set_bg(frame, 0.0, 121.0 / 255.0, 194.0 / 255.0);
	}
	gtk_container_set_border_width(GTK_CONTAINER(frame), 1);
	gtk_widget_set_hexpand(frame, FALSE);
	gtk_widget_set_size_request(frame, k_stack_width - 10, -1);

	GtkWidget *root = make_panel();
	set_bg(root, 1.0, 1.0, 1.0);
	GtkWidget *root_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
	gtk_container_add(GTK_CONTAINER(root), root_box);
	gtk_container_add(GTK_CONTAINER(frame), root);

	GtkWidget *head = make_panel();
	if (urgent) {
		set_bg(head, 229.0 / 255.0, 57.0 / 255.0, 53.0 / 255.0);
	} else {
		set_bg(head, 0.0, 121.0 / 255.0, 194.0 / 255.0);
	}
	GtkWidget *head_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
	gtk_widget_set_margin_start(head_box, 10);
	gtk_widget_set_margin_end(head_box, 10);
	gtk_widget_set_margin_top(head_box, 8);
	gtk_widget_set_margin_bottom(head_box, 8);
	gtk_container_add(GTK_CONTAINER(head), head_box);

	GtkWidget *status_icon = make_status_icon(urgent);
	const char *title_text = (req->title != NULL && req->title[0] != '\0') ? req->title : "Уведомление";
	GtkWidget *title = gtk_label_new(title_text);
	gtk_label_set_line_wrap(GTK_LABEL(title), TRUE);
	gtk_label_set_line_wrap_mode(GTK_LABEL(title), PANGO_WRAP_WORD_CHAR);
	gtk_label_set_max_width_chars(GTK_LABEL(title), 26);
	gtk_label_set_xalign(GTK_LABEL(title), 0.0);
	gtk_widget_set_halign(title, GTK_ALIGN_FILL);
	gtk_widget_set_valign(title, GTK_ALIGN_CENTER);
	set_fg(title, 1.0, 1.0, 1.0);
	set_font(title, "HeliosCond", 14, 1);

	GtkWidget *close_btn = make_close_button(urgent);
	gtk_box_pack_start(GTK_BOX(head_box), status_icon, FALSE, FALSE, 0);
	gtk_box_pack_start(GTK_BOX(head_box), title, TRUE, TRUE, 0);
	gtk_box_pack_end(GTK_BOX(head_box), close_btn, FALSE, FALSE, 0);

	GtkWidget *content = make_panel();
	set_bg(content, 1.0, 1.0, 1.0);
	GtkWidget *content_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
	gtk_widget_set_margin_start(content_box, 12);
	gtk_widget_set_margin_end(content_box, 12);
	gtk_widget_set_margin_top(content_box, 0);
	gtk_widget_set_margin_bottom(content_box, 0);
	gtk_container_add(GTK_CONTAINER(content), content_box);

	const char *body_text = (req->body != NULL && req->body[0] != '\0') ? req->body : "—";
	GtkWidget *body = gtk_label_new(body_text);
	gtk_label_set_line_wrap(GTK_LABEL(body), TRUE);
	gtk_label_set_line_wrap_mode(GTK_LABEL(body), PANGO_WRAP_WORD_CHAR);
	gtk_label_set_width_chars(GTK_LABEL(body), 36);
	gtk_label_set_max_width_chars(GTK_LABEL(body), 36);
	gtk_label_set_xalign(GTK_LABEL(body), 0.0);
	gtk_widget_set_halign(body, GTK_ALIGN_FILL);
	set_fg(body, 92.0 / 255.0, 107.0 / 255.0, 115.0 / 255.0);
	set_font(body, "HeliosCond", 13, 0);

	/* Верх/низ content симметрично через spacer — margin в scrolled window обрезается. */
	GtkWidget *pad_top = gtk_event_box_new();
	gtk_widget_set_size_request(pad_top, -1, 10);
	set_bg(pad_top, 1.0, 1.0, 1.0);
	gtk_box_pack_start(GTK_BOX(content_box), pad_top, FALSE, FALSE, 0);
	gtk_box_pack_start(GTK_BOX(content_box), body, FALSE, FALSE, 0);

	if (state->open_url != NULL && state->open_url[0] != '\0') {
		GtkWidget *open_btn = gtk_button_new_with_label("Подробности");
		gtk_button_set_relief(GTK_BUTTON(open_btn), GTK_RELIEF_NONE);
		gtk_widget_set_can_focus(open_btn, FALSE);
		gtk_widget_set_halign(open_btn, GTK_ALIGN_START);
		set_bg(open_btn, 1.0, 1.0, 1.0);
		g_object_set_data(G_OBJECT(open_btn), "urgent", GINT_TO_POINTER(urgent));
		apply_open_fg(open_btn, urgent, 0);
		set_font(open_btn, "HeliosCond", 12, 1);
		apply_hand_on_hover(open_btn);
		g_signal_connect(open_btn, "enter-notify-event", G_CALLBACK(on_open_enter), NULL);
		g_signal_connect(open_btn, "leave-notify-event", G_CALLBACK(on_open_leave), NULL);
		g_signal_connect(open_btn, "clicked", G_CALLBACK(on_open_clicked), state);
		gtk_box_pack_start(GTK_BOX(content_box), open_btn, FALSE, FALSE, 0);
	}

	GtkWidget *pad_bottom = gtk_event_box_new();
	gtk_widget_set_size_request(pad_bottom, -1, 10);
	set_bg(pad_bottom, 1.0, 1.0, 1.0);
	gtk_box_pack_start(GTK_BOX(content_box), pad_bottom, FALSE, FALSE, 0);

	gtk_box_pack_start(GTK_BOX(root_box), head, FALSE, FALSE, 0);
	gtk_box_pack_start(GTK_BOX(root_box), content, FALSE, FALSE, 0);

	g_signal_connect(close_btn, "clicked", G_CALLBACK(on_close_clicked), state);
	g_signal_connect(frame, "destroy", G_CALLBACK(on_card_destroy), state);
	return frame;
}

static gboolean show_idle(gpointer data) {
	OgToastRequest *req = (OgToastRequest *)data;
	ensure_host();

	OgToastCard *state = g_new0(OgToastCard, 1);
	state->open_url = req->open_url;
	req->open_url = NULL;
	state->closed_id = req->closed_id;
	state->closed_flag = g_new0(int, 1);

	GtkWidget *card = build_card(req, state);
	state->card = card;
	gtk_box_pack_start(GTK_BOX(g_host.list), card, FALSE, FALSE, 0);
	g_host.card_count++;

	gtk_widget_show_all(g_host.window);
	host_relayout();

	free_request(req);
	return G_SOURCE_REMOVE;
}

/* Отдельный CSS только для скролла — если Fly его отвергнет, карточки не пострадают. */
static void load_scrollbar_css(void) {
	GtkCssProvider *provider = gtk_css_provider_new();
	const char *css =
		"#toast-stack-scroll scrollbar {"
		"  background-color: rgba(0, 74, 119, 0.06);"
		"  border: none;"
		"  min-width: 10px;"
		"}"
		"#toast-stack-scroll scrollbar.vertical {"
		"  min-width: 10px;"
		"  padding: 2px;"
		"}"
		"#toast-stack-scroll scrollbar trough {"
		"  background-color: rgba(0, 74, 119, 0.08);"
		"  border: none;"
		"  border-radius: 6px;"
		"}"
		"#toast-stack-scroll scrollbar slider {"
		"  background-color: rgba(0, 74, 119, 0.45);"
		"  border: none;"
		"  border-radius: 6px;"
		"  min-width: 8px;"
		"  min-height: 32px;"
		"  margin: 0;"
		"}"
		"#toast-stack-scroll scrollbar slider:hover {"
		"  background-color: rgba(0, 74, 119, 0.65);"
		"}"
		"#toast-stack-scroll scrollbar slider:active {"
		"  background-color: rgba(0, 74, 119, 0.8);"
		"}"
		"#toast-stack-scroll scrollbar button {"
		"  min-height: 0;"
		"  min-width: 0;"
		"  padding: 0;"
		"  border: none;"
		"  background-color: transparent;"
		"  background-image: none;"
		"  opacity: 0;"
		"}";

	GError *error = NULL;
	if (!gtk_css_provider_load_from_data(provider, css, -1, &error)) {
		g_warning("scrollbar css: %s", error != NULL ? error->message : "unknown");
		if (error != NULL) {
			g_error_free(error);
		}
		g_object_unref(provider);
		return;
	}
	GdkScreen *screen = gdk_screen_get_default();
	if (screen != NULL) {
		gtk_style_context_add_provider_for_screen(
			screen,
			GTK_STYLE_PROVIDER(provider),
			GTK_STYLE_PROVIDER_PRIORITY_USER
		);
	}
	g_object_unref(provider);
}

static void load_helios_fonts(void) {
	const char *dirs[] = {
		"/usr/share/officenotifications/fonts",
		"packaging/fonts",
		"fonts",
		NULL,
	};
	const char *files[] = {
		"HeliosCond-Regular.ttf",
		"HeliosCond-Bold.ttf",
		NULL,
	};
	FcConfig *cfg = FcConfigGetCurrent();
	if (cfg == NULL) {
		return;
	}
	for (int d = 0; dirs[d] != NULL; d++) {
		int loaded = 0;
		for (int f = 0; files[f] != NULL; f++) {
			char path[512];
			g_snprintf(path, sizeof(path), "%s/%s", dirs[d], files[f]);
			if (!g_file_test(path, G_FILE_TEST_IS_REGULAR)) {
				continue;
			}
			if (FcConfigAppFontAddFile(cfg, (const FcChar8 *)path)) {
				loaded = 1;
			}
		}
		if (loaded) {
			FcConfigBuildFonts(cfg);
			return;
		}
	}
	g_warning("шрифт HeliosCond не найден — будет системный sans-serif");
}

int og_toast_init(void) {
	if (!gtk_init_check(NULL, NULL)) {
		return 1;
	}
	load_helios_fonts();
	load_scrollbar_css();
	return 0;
}

void og_toast_main(void) {
	gtk_main();
}

static gboolean quit_idle(gpointer data) {
	(void)data;
	gtk_main_quit();
	return G_SOURCE_REMOVE;
}

void og_toast_quit(void) {
	g_idle_add(quit_idle, NULL);
}

void og_toast_show(
	const char *title,
	const char *body,
	const char *open_url,
	int urgent,
	void *closed_id
) {
	OgToastRequest *req = g_new0(OgToastRequest, 1);
	req->title = g_strdup(title != NULL ? title : "");
	req->body = g_strdup(body != NULL ? body : "");
	if (open_url != NULL && open_url[0] != '\0') {
		req->open_url = g_strdup(open_url);
	}
	req->urgent = urgent ? 1 : 0;
	req->closed_id = closed_id;
	g_idle_add(show_idle, req);
}
