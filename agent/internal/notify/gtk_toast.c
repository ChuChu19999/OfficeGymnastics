//go:build linux && cgo

#include "gtk_toast.h"

#include <cairo.h>
#include <fontconfig/fontconfig.h>
#include <gtk/gtk.h>
#include <stdlib.h>
#include <string.h>
#include <webkit2/webkit2.h>
#ifdef GDK_WINDOWING_X11
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xresource.h>
#include <X11/Xutil.h>
#include <gdk/gdkx.h>
#endif

typedef struct {
	char *title;
	char *body;
	char *open_url;
	int urgent;
	void *closed_id;
} OgToastRequest;

static struct {
	GtkWidget *window;
	WebKitWebView *view;
	int ready;
	int card_count;
	GHashTable *closed_by_id; /* id string → closed_id */
	GList *pending; /* OgToastRequest* до ready */
	int pending_ticks;
	guint pending_watch_id;
	gint last_css_w;
	gint last_css_h;
	gulong screen_size_id;
	gulong screen_monitors_id;
	gulong dpi_notify_id;
	guint relayout_id;
	guint relayout_late_id;
	guint scale_watch_id;
	gdouble last_scale;
	gint last_work_w;
	gint last_work_h;
	gint last_notify_stamp;
	gint last_host_w;
	gint last_host_h;
	guint shrink_id;
	gint shrink_tries;
} g_host;

static const gint k_margin_x = 20;
/* Рабочая область уже без панели: небольшой зазор, без лишнего подъёма на 64px. */
static const gint k_margin_y = 12;
static const gint k_margin_top = 12;
static const gint k_notify_gap = 8;
static const gint k_stack_width = 360;
static const gint k_min_height = 48;
static const gint k_corner_radius = 10;
static const GdkRGBA k_card_bg = {0.984313725, 0.988235294, 0.988235294, 1.0};

static void free_request(OgToastRequest *req) {
	if (req == NULL) {
		return;
	}
	g_free(req->title);
	g_free(req->body);
	g_free(req->open_url);
	g_free(req);
}

static char *json_quote(const char *s) {
	GString *out = g_string_new("\"");
	if (s == NULL) {
		s = "";
	}
	for (const unsigned char *p = (const unsigned char *)s; *p != '\0'; p++) {
		switch (*p) {
		case '\\':
		case '"':
			g_string_append_c(out, '\\');
			g_string_append_c(out, (char)*p);
			break;
		case '\n':
			g_string_append(out, "\\n");
			break;
		case '\r':
			g_string_append(out, "\\r");
			break;
		case '\t':
			g_string_append(out, "\\t");
			break;
		default:
			if (*p < 0x20) {
				g_string_append_printf(out, "\\u%04x", *p);
			} else {
				g_string_append_c(out, (char)*p);
			}
			break;
		}
	}
	g_string_append_c(out, '"');
	return g_string_free(out, FALSE);
}

static void inject_toast_now(OgToastRequest *req);
static void host_relayout(void);
static void host_position_with_size(gint width, gint height);
static void schedule_relayout(void);

static gint round_to_int(gdouble value) {
	return (gint)(value + (value >= 0.0 ? 0.5 : -0.5));
}

#ifdef GDK_WINDOWING_X11
static int (*g_prev_x_error)(Display *, XErrorEvent *) = NULL;
static int g_x_error_guard = 0;

/* Окно Fly может исчезнуть между QueryTree и GetWindowAttributes — BadWindow не должен валить процесс. */
static int ignore_stale_x_window(Display *dpy, XErrorEvent *event) {
	if (event != NULL &&
		(event->error_code == BadWindow ||
		 event->error_code == BadDrawable ||
		 event->error_code == BadMatch)) {
		return 0;
	}
	if (g_prev_x_error != NULL) {
		return g_prev_x_error(dpy, event);
	}
	return 0;
}

static void begin_x_error_guard(void) {
	if (g_x_error_guard == 0) {
		g_prev_x_error = XSetErrorHandler(ignore_stale_x_window);
	}
	g_x_error_guard++;
}

static void end_x_error_guard(Display *dpy) {
	if (dpy != NULL) {
		XSync(dpy, False);
	}
	if (g_x_error_guard > 0) {
		g_x_error_guard--;
	}
	if (g_x_error_guard == 0) {
		XSetErrorHandler(g_prev_x_error);
		g_prev_x_error = NULL;
	}
}

/* Fly пишет масштаб в Xft.dpi ресурса X, GTK не всегда успевает его подхватить. */
static gdouble xft_dpi_from_xresources(void) {
	GdkDisplay *display = gdk_display_get_default();
	if (display == NULL || !GDK_IS_X11_DISPLAY(display)) {
		return -1.0;
	}
	Display *dpy = gdk_x11_display_get_xdisplay(display);
	Atom prop = XInternAtom(dpy, "RESOURCE_MANAGER", True);
	if (prop == None) {
		return -1.0;
	}
	Atom actual_type = None;
	int actual_format = 0;
	unsigned long nitems = 0;
	unsigned long bytes_after = 0;
	unsigned char *data = NULL;
	/* Читаем свойство заново: XResourceManagerString кэширует xrdb на старте процесса. */
	if (XGetWindowProperty(
			dpy,
			DefaultRootWindow(dpy),
			prop,
			0,
			100000,
			False,
			XA_STRING,
			&actual_type,
			&actual_format,
			&nitems,
			&bytes_after,
			&data
		) != Success || data == NULL) {
		return -1.0;
	}
	XrmDatabase db = XrmGetStringDatabase((char *)data);
	XFree(data);
	if (db == NULL) {
		return -1.0;
	}
	XrmValue value;
	char *type = NULL;
	gdouble dpi = -1.0;
	if (XrmGetResource(db, "Xft.dpi", "Xft.Dpi", &type, &value) && value.addr != NULL) {
		dpi = g_ascii_strtod(value.addr, NULL);
	}
	XrmDestroyDatabase(db);
	return dpi;
}
#endif

/* Масштаб интерфейса по Xft.dpi: CSS в px сам по себе DPI не учитывает. */
static gdouble ui_scale_factor(GtkWidget *widget) {
	GdkScreen *screen = NULL;
	if (widget != NULL) {
		screen = gtk_widget_get_screen(widget);
	}
	if (screen == NULL) {
		screen = gdk_screen_get_default();
	}
	gdouble dpi = 96.0;
	GtkSettings *settings = gtk_settings_get_default();
	gboolean have_dpi = FALSE;
	if (settings != NULL) {
		gint xft_dpi = -1;
		g_object_get(settings, "gtk-xft-dpi", &xft_dpi, NULL);
		/* gtk-xft-dpi хранится как DPI * 1024; -1 значит брать экран. */
		if (xft_dpi > 0) {
			dpi = xft_dpi / 1024.0;
			have_dpi = TRUE;
		}
	}
	if (!have_dpi && screen != NULL) {
		gdouble res = gdk_screen_get_resolution(screen);
		if (res > 1.0) {
			dpi = res;
		}
	}
#ifdef GDK_WINDOWING_X11
	{
		gdouble xdpi = xft_dpi_from_xresources();
		if (xdpi > 1.0) {
			dpi = xdpi;
		}
	}
#endif
	gdouble scale = dpi / 96.0;
	if (scale < 0.75) {
		scale = 0.75;
	}
	if (scale > 2.5) {
		scale = 2.5;
	}
	return scale;
}

static gint scaled_px(GtkWidget *widget, gint px) {
	return round_to_int(px * ui_scale_factor(widget));
}

static gdouble current_zoom(void) {
	if (g_host.view == NULL) {
		return 1.0;
	}
	gdouble zoom = webkit_web_view_get_zoom_level(g_host.view);
	if (zoom < 0.1) {
		return 1.0;
	}
	return zoom;
}

static void apply_view_zoom(void) {
	if (g_host.view == NULL || g_host.window == NULL) {
		return;
	}
	webkit_web_view_set_zoom_level(g_host.view, ui_scale_factor(g_host.window));
}

static gboolean get_monitor_workarea(GtkWidget *widget, GdkRectangle *geo) {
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
	gdk_monitor_get_workarea(monitor, geo);
	if (geo->width < 1 || geo->height < 1) {
		gdk_monitor_get_geometry(monitor, geo);
	}
	return TRUE;
}

#ifdef GDK_WINDOWING_X11
static gboolean class_looks_like_system_notify(const char *res_name, const char *res_class) {
	gchar *name = g_ascii_strdown(res_name != NULL ? res_name : "", -1);
	gchar *cls = g_ascii_strdown(res_class != NULL ? res_class : "", -1);
	gboolean match =
		strstr(name, "notify") != NULL ||
		strstr(cls, "notify") != NULL ||
		strstr(name, "notification") != NULL ||
		strstr(cls, "notification") != NULL;
	gboolean ours =
		strstr(name, "officenotification") != NULL ||
		strstr(cls, "officenotification") != NULL;
	g_free(name);
	g_free(cls);
	return match && !ours;
}

static gboolean window_is_system_notify(Display *dpy, Window win) {
	XClassHint hint;
	gboolean match = FALSE;
	memset(&hint, 0, sizeof(hint));
	if (XGetClassHint(dpy, win, &hint) != 0) {
		match = class_looks_like_system_notify(hint.res_name, hint.res_class);
		if (hint.res_name != NULL) {
			XFree(hint.res_name);
		}
		if (hint.res_class != NULL) {
			XFree(hint.res_class);
		}
	}
	return match;
}

static void append_system_notify_rects_from(Display *dpy, Window root, Window win, GArray *rects) {
	XWindowAttributes attr;
	if (XGetWindowAttributes(dpy, win, &attr) != 0 &&
		attr.map_state == IsViewable &&
		attr.width >= 40 &&
		attr.height >= 30 &&
		window_is_system_notify(dpy, win)) {
		int rx = 0;
		int ry = 0;
		Window child_ret = None;
		if (XTranslateCoordinates(dpy, win, root, 0, 0, &rx, &ry, &child_ret)) {
			GdkRectangle rect;
			rect.x = rx;
			rect.y = ry;
			rect.width = attr.width;
			rect.height = attr.height;
			g_array_append_val(rects, rect);
		}
	}
	Window root_ret = None;
	Window parent_ret = None;
	Window *children = NULL;
	unsigned int nchildren = 0;
	if (XQueryTree(dpy, win, &root_ret, &parent_ret, &children, &nchildren) == 0 || children == NULL) {
		return;
	}
	for (unsigned int i = 0; i < nchildren; i++) {
		append_system_notify_rects_from(dpy, root, children[i], rects);
	}
	XFree(children);
}

/* Собрать видимые окна уведомлений Astra в координатах экрана. */
static void append_system_notify_rects(GArray *rects) {
	GdkDisplay *display = gdk_display_get_default();
	if (display == NULL || !GDK_IS_X11_DISPLAY(display) || rects == NULL) {
		return;
	}
	Display *dpy = gdk_x11_display_get_xdisplay(display);
	Window root = DefaultRootWindow(dpy);
	begin_x_error_guard();
	append_system_notify_rects_from(dpy, root, root, rects);
	end_x_error_guard(dpy);
}

static gint system_notify_stamp(void) {
	GArray *rects = g_array_new(FALSE, FALSE, sizeof(GdkRectangle));
	append_system_notify_rects(rects);
	gint stamp = (gint)rects->len * 1000003;
	for (guint i = 0; i < rects->len; i++) {
		GdkRectangle *rect = &g_array_index(rects, GdkRectangle, i);
		stamp = stamp * 33 + rect->x + rect->y * 3 + rect->width * 5 + rect->height * 7;
	}
	g_array_free(rects, TRUE);
	return stamp;
}

/* Сдвинуть тост, чтобы он не пересекался с всплывающими уведомлениями Astra. */
static void avoid_system_notifications(
	const GdkRectangle *work,
	gint width,
	gint height,
	gint gap,
	gint *x,
	gint *y
) {
	GArray *rects = g_array_new(FALSE, FALSE, sizeof(GdkRectangle));
	append_system_notify_rects(rects);
	if (rects->len == 0) {
		g_array_free(rects, TRUE);
		return;
	}
	gint work_mid = work->y + work->height / 2;
	for (guint pass = 0; pass < rects->len + 1; pass++) {
		gboolean moved = FALSE;
		GdkRectangle toast;
		toast.x = *x;
		toast.y = *y;
		toast.width = width;
		toast.height = height;
		for (guint i = 0; i < rects->len; i++) {
			GdkRectangle *notify = &g_array_index(rects, GdkRectangle, i);
			gboolean overlap_x = toast.x < notify->x + notify->width + gap && notify->x < toast.x + toast.width + gap;
			gboolean overlap_y = toast.y < notify->y + notify->height + gap && notify->y < toast.y + toast.height + gap;
			if (!overlap_x || !overlap_y) {
				continue;
			}
			gint notify_mid = notify->y + notify->height / 2;
			if (notify_mid >= work_mid) {
				*y = notify->y - height - gap;
			} else {
				*y = notify->y + notify->height + gap;
			}
			moved = TRUE;
		}
		if (!moved) {
			break;
		}
	}
	if (*y < work->y + gap) {
		*y = work->y + gap;
	}
	if (*y + height > work->y + work->height - gap) {
		*y = work->y + work->height - gap - height;
	}
	g_array_free(rects, TRUE);
}
#else
static gint system_notify_stamp(void) {
	return 0;
}

static void avoid_system_notifications(
	const GdkRectangle *work,
	gint width,
	gint height,
	gint gap,
	gint *x,
	gint *y
) {
	(void)work;
	(void)width;
	(void)height;
	(void)gap;
	(void)x;
	(void)y;
}
#endif

static gint max_stack_height(GtkWidget *widget) {
	GdkRectangle geo;
	if (!get_monitor_workarea(widget, &geo)) {
		return 480;
	}
	const gint margin_y = scaled_px(widget, k_margin_y);
	const gint margin_top = scaled_px(widget, k_margin_top);
	const gint by_margin = geo.height - margin_y - margin_top;
	const gint by_ratio = (gint)(geo.height * 0.55);
	gint max_h = by_margin < by_ratio ? by_margin : by_ratio;
	if (max_h < 160) {
		max_h = 160;
	}
	return max_h;
}

static gint max_stack_height_css(GtkWidget *widget) {
	gdouble zoom = current_zoom();
	gint css = round_to_int(max_stack_height(widget) / zoom);
	if (css < 160) {
		css = 160;
	}
	return css;
}

static void cairo_rounded_rect(cairo_t *cr, gdouble w, gdouble h, gdouble r) {
	if (r * 2.0 > w) {
		r = w / 2.0;
	}
	if (r * 2.0 > h) {
		r = h / 2.0;
	}
	cairo_new_sub_path(cr);
	cairo_arc(cr, w - r, r, r, -G_PI_2, 0);
	cairo_arc(cr, w - r, h - r, r, 0, G_PI_2);
	cairo_arc(cr, r, h - r, r, G_PI_2, G_PI);
	cairo_arc(cr, r, r, r, G_PI, 3.0 * G_PI_2);
	cairo_close_path(cr);
}

/* Форма окна срезает квадратный фон, если WebKit/тема не отдали прозрачные углы. */
static void apply_window_shape(void) {
	if (g_host.window == NULL) {
		return;
	}
	GdkWindow *gdk_window = gtk_widget_get_window(g_host.window);
	if (gdk_window == NULL) {
		return;
	}
	gint width = 0;
	gint height = 0;
	gtk_window_get_size(GTK_WINDOW(g_host.window), &width, &height);
	if (width < 2 || height < 2) {
		return;
	}
	cairo_surface_t *surface = cairo_image_surface_create(CAIRO_FORMAT_A1, width, height);
	cairo_t *cr = cairo_create(surface);
	cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
	cairo_paint(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
	cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 1.0);
	cairo_rounded_rect(cr, width, height, scaled_px(g_host.window, k_corner_radius));
	cairo_fill(cr);
	cairo_destroy(cr);
	cairo_region_t *region = gdk_cairo_region_create_from_surface(surface);
	cairo_surface_destroy(surface);
	if (region != NULL) {
		/* GTK3: shape на виджете надёжнее прямого GdkWindow на Astra без композитора. */
		gtk_widget_shape_combine_region(g_host.window, region);
		gdk_window_shape_combine_region(gdk_window, region, 0, 0);
		cairo_region_destroy(region);
	}
}

static gboolean on_host_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
	(void)widget;
	(void)user_data;
	cairo_save(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
	cairo_set_source_rgba(cr, k_card_bg.red, k_card_bg.green, k_card_bg.blue, 1.0);
	cairo_paint(cr);
	cairo_restore(cr);
	return FALSE;
}

static void apply_transparent_css(GtkWidget *widget) {
	GtkCssProvider *provider = gtk_css_provider_new();
	gtk_css_provider_load_from_data(
		provider,
		"window, window.background, decoration {"
		"  background-color: #fbfbfc;"
		"  background-image: none;"
		"  box-shadow: none;"
		"  border: none;"
		"}",
		-1,
		NULL
	);
	gtk_style_context_add_provider(
		gtk_widget_get_style_context(widget),
		GTK_STYLE_PROVIDER(provider),
		GTK_STYLE_PROVIDER_PRIORITY_USER
	);
	g_object_unref(provider);
}

static gboolean host_width_ready(void) {
	if (g_host.window == NULL) {
		return FALSE;
	}
	gint width = 0;
	gint height = 0;
	gtk_window_get_size(GTK_WINDOW(g_host.window), &width, &height);
	(void)height;
	return width + 12 >= scaled_px(g_host.window, k_stack_width);
}

static void pump_gtk(void) {
	while (gtk_events_pending()) {
		gtk_main_iteration();
	}
}

static gboolean shrink_retry_tick(gpointer data);

static void schedule_shrink_if_needed(void) {
	if (g_host.window == NULL || g_host.last_host_w < 2 || g_host.last_host_h < 2) {
		return;
	}
	gint width = 0;
	gint height = 0;
	gtk_window_get_size(GTK_WINDOW(g_host.window), &width, &height);
	if (width <= g_host.last_host_w + 2 && height <= g_host.last_host_h + 2) {
		g_host.shrink_tries = 0;
		return;
	}
	if (g_host.shrink_id == 0) {
		g_host.shrink_id = g_timeout_add(80, shrink_retry_tick, NULL);
	}
}

static gboolean shrink_retry_tick(gpointer data) {
	(void)data;
	g_host.shrink_id = 0;
	if (g_host.window == NULL || g_host.card_count < 1) {
		g_host.shrink_tries = 0;
		return G_SOURCE_REMOVE;
	}
	g_host.shrink_tries++;
	host_position_with_size(g_host.last_host_w, g_host.last_host_h);
	if (g_host.shrink_tries >= 15) {
		g_host.shrink_tries = 0;
	}
	return G_SOURCE_REMOVE;
}

static void host_position_with_size(gint width, gint height) {
	if (g_host.window == NULL) {
		return;
	}
	GdkRectangle geo;
	if (!get_monitor_workarea(g_host.window, &geo)) {
		return;
	}
	if (width <= 0) {
		width = scaled_px(g_host.window, k_stack_width);
	}
	if (height < 1) {
		height = 1;
	}
	const gint margin_x = scaled_px(g_host.window, k_margin_x);
	const gint margin_y = scaled_px(g_host.window, k_margin_y);
	const gint margin_top = scaled_px(g_host.window, k_margin_top);
	const gint max_w = geo.width - margin_x * 2;
	if (max_w > 80 && width > max_w) {
		width = max_w;
	}
	const gint bottom = geo.y + geo.height - margin_y;
	const gint min_top = geo.y + margin_top;
	if (bottom - height < min_top) {
		height = bottom - min_top;
		if (height < 1) {
			height = 1;
		}
	}
	gint x = geo.x + geo.width - width - margin_x;
	gint y = bottom - height;
	if (x < geo.x + margin_x) {
		x = geo.x + margin_x;
	}
	avoid_system_notifications(&geo, width, height, scaled_px(g_host.window, k_notify_gap), &x, &y);
	g_host.last_notify_stamp = system_notify_stamp();
	/* На Wayland resize/move часто игнорятся — size_request на окно и WebView обязателен. */
	if (g_host.view != NULL) {
		gtk_widget_set_size_request(GTK_WIDGET(g_host.view), width, height);
	}
	gtk_widget_set_size_request(g_host.window, width, height);
	gtk_window_set_default_size(GTK_WINDOW(g_host.window), width, height);
	gtk_window_resize(GTK_WINDOW(g_host.window), width, height);
	gtk_window_move(GTK_WINDOW(g_host.window), x, y);
	{
		GdkWindow *gdk_window = gtk_widget_get_window(g_host.window);
		if (gdk_window != NULL) {
			gdk_window_move_resize(gdk_window, x, y, width, height);
		}
	}
	g_host.last_host_w = width;
	g_host.last_host_h = height;
	gtk_window_present(GTK_WINDOW(g_host.window));
	apply_window_shape();
	schedule_shrink_if_needed();
}

static void host_hide_if_empty(void) {
	if (g_host.window == NULL || g_host.card_count > 0) {
		return;
	}
	/* Сразу снимаем окно: на Astra 1.7 WebKit иначе успевает показать чёрный кадр. */
	gtk_widget_hide(g_host.window);
	GdkWindow *gdk_window = gtk_widget_get_window(g_host.window);
	if (gdk_window != NULL) {
		gdk_window_hide(gdk_window);
	}
	g_host.last_css_w = 0;
	g_host.last_css_h = 0;
	g_host.last_host_w = 0;
	g_host.last_host_h = 0;
	if (g_host.shrink_id != 0) {
		g_source_remove(g_host.shrink_id);
		g_host.shrink_id = 0;
	}
	g_host.shrink_tries = 0;
}

static void flush_pending_toasts(void) {
	GList *list = g_host.pending;
	g_host.pending = NULL;
	for (GList *it = list; it != NULL; it = it->next) {
		inject_toast_now((OgToastRequest *)it->data);
	}
	g_list_free(list);
}

static void mark_host_ready(void) {
	if (g_host.ready) {
		flush_pending_toasts();
		return;
	}
	g_host.ready = 1;
	flush_pending_toasts();
}

static void finish_close_id(const char *id) {
	if (id == NULL || id[0] == '\0' || g_host.closed_by_id == NULL) {
		return;
	}
	gpointer closed_id = g_hash_table_lookup(g_host.closed_by_id, id);
	if (closed_id == NULL) {
		return;
	}
	g_hash_table_remove(g_host.closed_by_id, id);
	if (g_host.card_count > 0) {
		g_host.card_count--;
	}
	ogGoToastClosed(closed_id);
	host_hide_if_empty();
}

static void open_url(const char *url) {
	if (url == NULL || url[0] == '\0') {
		return;
	}
	GError *error = NULL;
	if (!g_app_info_launch_default_for_uri(url, NULL, &error)) {
		g_warning("не удалось открыть URL: %s", error != NULL ? error->message : "unknown");
		if (error != NULL) {
			g_error_free(error);
		}
	}
}

static void apply_css_size(gint css_w, gint css_h) {
	if (g_host.window != NULL && !host_width_ready() && css_h > k_min_height * 2) {
		/* Замер пришёл, пока WebView ещё узкий — ждём нормальную ширину. */
		schedule_relayout();
		return;
	}
	g_host.last_css_w = css_w;
	g_host.last_css_h = css_h;
	gdouble zoom = current_zoom();
	gint width = round_to_int(css_w * zoom);
	gint height = round_to_int(css_h * zoom);
	gint max_h = max_stack_height(g_host.window);
	if (height > max_h) {
		height = max_h;
	}
	if (g_host.window != NULL && g_host.card_count > 0 && css_h >= k_min_height) {
		gtk_widget_show_all(g_host.window);
		host_position_with_size(width, height);
	}
}

static void handle_native_payload(const char *msg) {
	if (msg == NULL || msg[0] == '\0') {
		return;
	}
	g_message("toast native: %s", msg);
	if (g_strcmp0(msg, "ready") == 0) {
		mark_host_ready();
	} else if (g_strcmp0(msg, "empty") == 0) {
		g_host.card_count = 0;
		host_hide_if_empty();
	} else if (g_str_has_prefix(msg, "close\t")) {
		finish_close_id(msg + 6);
	} else if (g_str_has_prefix(msg, "open\t")) {
		open_url(msg + 5);
	} else if (g_str_has_prefix(msg, "resize\t")) {
		int width = k_stack_width;
		int height = k_min_height;
		int need_scroll = 0;
		if (sscanf(msg + 7, "%d\t%d\t%d", &width, &height, &need_scroll) >= 2) {
			(void)need_scroll;
			/* Отсекаем мусорные 1–2px до первой нормальной вёрстки. */
			apply_css_size(width, height);
		}
	}
}

/* Документация WebKitGTK: аргумент — WebKitJavascriptResult (webkit2gtk-4.0/4.1). */
static void on_native_message(
	WebKitUserContentManager *manager,
	WebKitJavascriptResult *js_result,
	gpointer user_data
) {
	(void)manager;
	(void)user_data;
	if (js_result == NULL) {
		return;
	}
	JSCValue *value = webkit_javascript_result_get_js_value(js_result);
	if (value == NULL || !jsc_value_is_string(value)) {
		return;
	}
	char *msg = jsc_value_to_string(value);
	handle_native_payload(msg);
	g_free(msg);
}

static gboolean on_decide_policy(
	WebKitWebView *web_view,
	WebKitPolicyDecision *decision,
	WebKitPolicyDecisionType decision_type,
	gpointer user_data
) {
	(void)web_view;
	(void)user_data;
	if (decision_type == WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) {
		webkit_policy_decision_ignore(decision);
		return TRUE;
	}
	if (decision_type == WEBKIT_POLICY_DECISION_TYPE_NAVIGATION_ACTION) {
		WebKitNavigationPolicyDecision *nav = WEBKIT_NAVIGATION_POLICY_DECISION(decision);
		WebKitNavigationAction *action = webkit_navigation_policy_decision_get_navigation_action(nav);
		WebKitURIRequest *request = webkit_navigation_action_get_request(action);
		const gchar *uri = request != NULL ? webkit_uri_request_get_uri(request) : NULL;
		if (uri != NULL && (g_str_has_prefix(uri, "http:") || g_str_has_prefix(uri, "https:"))) {
			webkit_policy_decision_ignore(decision);
			return TRUE;
		}
		/* file:/about:/data: — явный use по документации decide-policy. */
		webkit_policy_decision_use(decision);
		return TRUE;
	}
	return FALSE;
}

static void on_host_destroy(GtkWidget *widget, gpointer user_data) {
	(void)widget;
	(void)user_data;
	if (g_host.closed_by_id != NULL) {
		GHashTableIter iter;
		gpointer key = NULL;
		gpointer value = NULL;
		g_hash_table_iter_init(&iter, g_host.closed_by_id);
		while (g_hash_table_iter_next(&iter, &key, &value)) {
			ogGoToastClosed(value);
		}
		g_hash_table_remove_all(g_host.closed_by_id);
	}
	g_host.window = NULL;
	g_host.view = NULL;
	g_host.ready = 0;
	g_host.card_count = 0;
	g_host.screen_size_id = 0;
	g_host.screen_monitors_id = 0;
	if (g_host.relayout_id != 0) {
		g_source_remove(g_host.relayout_id);
		g_host.relayout_id = 0;
	}
	if (g_host.relayout_late_id != 0) {
		g_source_remove(g_host.relayout_late_id);
		g_host.relayout_late_id = 0;
	}
	if (g_host.scale_watch_id != 0) {
		g_source_remove(g_host.scale_watch_id);
		g_host.scale_watch_id = 0;
	}
	if (g_host.shrink_id != 0) {
		g_source_remove(g_host.shrink_id);
		g_host.shrink_id = 0;
	}
	if (g_host.pending_watch_id != 0) {
		g_source_remove(g_host.pending_watch_id);
		g_host.pending_watch_id = 0;
	}
	if (g_host.pending != NULL) {
		for (GList *it = g_host.pending; it != NULL; it = it->next) {
			OgToastRequest *req = (OgToastRequest *)it->data;
			ogGoToastClosed(req->closed_id);
			free_request(req);
		}
		g_list_free(g_host.pending);
		g_host.pending = NULL;
	}
}

static char *find_toast_html_path(void) {
	const char *dirs[] = {
		"/usr/share/officenotifications",
		"packaging",
		".",
		NULL,
	};
	for (int i = 0; dirs[i] != NULL; i++) {
		char *path = g_build_filename(dirs[i], "toast-ui.html", NULL);
		if (g_file_test(path, G_FILE_TEST_IS_REGULAR)) {
			if (!g_path_is_absolute(path)) {
				char *cwd = g_get_current_dir();
				char *abs = g_build_filename(cwd, path, NULL);
				g_free(cwd);
				g_free(path);
				return abs;
			}
			return path;
		}
		g_free(path);
	}
	return NULL;
}

static void on_load_changed(WebKitWebView *web_view, WebKitLoadEvent load_event, gpointer user_data) {
	(void)user_data;
	const char *name = "?";
	switch (load_event) {
	case WEBKIT_LOAD_STARTED:
		name = "STARTED";
		break;
	case WEBKIT_LOAD_REDIRECTED:
		name = "REDIRECTED";
		break;
	case WEBKIT_LOAD_COMMITTED:
		name = "COMMITTED";
		break;
	case WEBKIT_LOAD_FINISHED:
		name = "FINISHED";
		break;
	}
	g_message(
		"toast load-changed: %s uri=%s",
		name,
		webkit_web_view_get_uri(web_view) != NULL ? webkit_web_view_get_uri(web_view) : "(null)"
	);
	if (load_event == WEBKIT_LOAD_FINISHED) {
		mark_host_ready();
		/* Хост нужен mapped для web-process; до карточки прячем, чтобы не мигала полоска. */
		if (g_host.card_count == 0 && g_host.window != NULL) {
			gtk_widget_hide(g_host.window);
		}
	}
}

static gboolean on_load_failed(
	WebKitWebView *web_view,
	WebKitLoadEvent load_event,
	gchar *failing_uri,
	GError *error,
	gpointer user_data
) {
	(void)web_view;
	(void)load_event;
	(void)user_data;
	g_warning(
		"toast-ui.html load failed (%s): %s",
		failing_uri != NULL ? failing_uri : "?",
		error != NULL ? error->message : "unknown"
	);
	return FALSE;
}

static void load_helios_fonts(void) {
	const char *dirs[] = {
		"/usr/share/fonts/truetype/officenotifications",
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
	int any = 0;
	for (int d = 0; dirs[d] != NULL; d++) {
		for (int f = 0; files[f] != NULL; f++) {
			char path[512];
			g_snprintf(path, sizeof(path), "%s/%s", dirs[d], files[f]);
			if (!g_file_test(path, G_FILE_TEST_IS_REGULAR)) {
				continue;
			}
			if (FcConfigAppFontAddFile(cfg, (const FcChar8 *)path)) {
				any = 1;
			}
		}
	}
	if (any) {
		FcConfigBuildFonts(cfg);
		return;
	}
	g_warning("шрифт HeliosCond не найден — будет системный sans-serif");
}

static void on_inject_js_finished(GObject *object, GAsyncResult *result, gpointer user_data);

static void eval_js(const char *script) {
	if (g_host.view == NULL || script == NULL) {
		return;
	}
	webkit_web_view_evaluate_javascript(
		g_host.view,
		script,
		-1,
		NULL,
		NULL,
		NULL,
		NULL,
		NULL
	);
}

static void host_relayout(void) {
	if (g_host.window == NULL || g_host.view == NULL) {
		return;
	}
	apply_view_zoom();
	if (g_host.card_count < 1) {
		return;
	}
	char *script = g_strdup_printf(
		"(function(){"
		"if(typeof window.ogToastSetMaxHeight==='function')window.ogToastSetMaxHeight(%d);"
		"if(typeof window.ogToastRelayout==='function')window.ogToastRelayout();"
		"})()",
		max_stack_height_css(g_host.window)
	);
	eval_js(script);
	g_free(script);
	if (g_host.last_css_w > 0 && g_host.last_css_h >= k_min_height) {
		apply_css_size(g_host.last_css_w, g_host.last_css_h);
	}
}

static gboolean relayout_timer(gpointer data) {
	guint *slot = (guint *)data;
	if (slot != NULL) {
		*slot = 0;
	}
	host_relayout();
	return G_SOURCE_REMOVE;
}

/* xrandr сначала шлёт событие, потом обновляет workarea — повтор через паузу. */
static void schedule_relayout(void) {
	if (g_host.relayout_id != 0) {
		g_source_remove(g_host.relayout_id);
		g_host.relayout_id = 0;
	}
	if (g_host.relayout_late_id != 0) {
		g_source_remove(g_host.relayout_late_id);
		g_host.relayout_late_id = 0;
	}
	g_host.relayout_id = g_timeout_add(300, relayout_timer, &g_host.relayout_id);
	g_host.relayout_late_id = g_timeout_add(900, relayout_timer, &g_host.relayout_late_id);
}

static void on_screen_layout_changed(GdkScreen *screen, gpointer user_data) {
	(void)screen;
	(void)user_data;
	schedule_relayout();
}

static void on_dpi_changed(GObject *settings, GParamSpec *pspec, gpointer user_data) {
	(void)settings;
	(void)pspec;
	(void)user_data;
	schedule_relayout();
}

static void on_size_allocate(GtkWidget *widget, GdkRectangle *allocation, gpointer user_data) {
	(void)widget;
	(void)allocation;
	(void)user_data;
	apply_window_shape();
}

static gboolean scale_watch_tick(gpointer data) {
	(void)data;
	if (g_host.window == NULL || g_host.card_count < 1) {
		return G_SOURCE_CONTINUE;
	}
	GdkRectangle geo;
	gdouble scale = ui_scale_factor(g_host.window);
	if (!get_monitor_workarea(g_host.window, &geo)) {
		return G_SOURCE_CONTINUE;
	}
	gint notify_stamp = system_notify_stamp();
	if (scale != g_host.last_scale || geo.width != g_host.last_work_w || geo.height != g_host.last_work_h || notify_stamp != g_host.last_notify_stamp) {
		g_host.last_scale = scale;
		g_host.last_work_w = geo.width;
		g_host.last_work_h = geo.height;
		g_host.last_notify_stamp = notify_stamp;
		host_relayout();
	}
	return G_SOURCE_CONTINUE;
}

static void connect_layout_watchers(GtkWidget *window) {
	GdkScreen *screen = gtk_widget_get_screen(window);
	if (screen != NULL && g_host.screen_size_id == 0) {
		g_host.screen_size_id = g_signal_connect(screen, "size-changed", G_CALLBACK(on_screen_layout_changed), NULL);
		g_host.screen_monitors_id = g_signal_connect(screen, "monitors-changed", G_CALLBACK(on_screen_layout_changed), NULL);
	}
	GtkSettings *settings = gtk_settings_get_default();
	if (settings != NULL && g_host.dpi_notify_id == 0) {
		g_host.dpi_notify_id = g_signal_connect(settings, "notify::gtk-xft-dpi", G_CALLBACK(on_dpi_changed), NULL);
	}
	if (g_host.scale_watch_id == 0) {
		g_host.last_scale = ui_scale_factor(window);
		GdkRectangle geo;
		if (get_monitor_workarea(window, &geo)) {
			g_host.last_work_w = geo.width;
			g_host.last_work_h = geo.height;
		}
		g_host.scale_watch_id = g_timeout_add(300, scale_watch_tick, NULL);
	}
}

/*
 * Документация WebKitGTK set_background_color:
 * RGBA visual + app-paintable на родителе до realize; без своего draw,
 * который затирает дочерний WebView.
 */
static void ensure_host(void) {
	if (g_host.window != NULL) {
		return;
	}
	if (g_host.closed_by_id == NULL) {
		g_host.closed_by_id = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);
	}

	GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
	gtk_window_set_title(GTK_WINDOW(window), "Сервис уведомлений");
	gtk_window_set_decorated(GTK_WINDOW(window), FALSE);
	gtk_window_set_keep_above(GTK_WINDOW(window), TRUE);
	gtk_window_set_skip_taskbar_hint(GTK_WINDOW(window), TRUE);
	gtk_window_set_skip_pager_hint(GTK_WINDOW(window), TRUE);
	/* TRUE: иначе GTK на Astra не уменьшает окно после ошибочной первой высоты. */
	gtk_window_set_resizable(GTK_WINDOW(window), TRUE);
	/* UTILITY+keep_above надёжнее NOTIFICATION: на Wayland NOTIFICATION часто не рисуют. */
	gtk_window_set_type_hint(GTK_WINDOW(window), GDK_WINDOW_TYPE_HINT_UTILITY);
	gtk_window_set_accept_focus(GTK_WINDOW(window), FALSE);
	gtk_window_set_focus_on_map(GTK_WINDOW(window), FALSE);

	/*
	 * Прозрачность по документации WebKitGTK set_background_color:
	 * RGBA visual + app-paintable до realize; HW accel остаётся NEVER (иначе снова чёрный экран).
	 */
	GdkScreen *screen = gtk_widget_get_screen(window);
	GdkVisual *rgba_visual = screen != NULL ? gdk_screen_get_rgba_visual(screen) : NULL;
	if (rgba_visual != NULL) {
		gtk_widget_set_visual(window, rgba_visual);
		gtk_widget_set_app_paintable(window, TRUE);
	} else {
		g_warning("нет RGBA visual — вокруг карточки останется непрозрачный фон");
	}
	apply_transparent_css(window);
	g_signal_connect(window, "draw", G_CALLBACK(on_host_draw), NULL);

#if WEBKIT_CHECK_VERSION(2, 26, 0)
	webkit_web_context_set_sandbox_enabled(webkit_web_context_get_default(), FALSE);
#endif

	WebKitUserContentManager *manager = webkit_user_content_manager_new();
	/*
	 * Документация register_script_message_handler:
	 * сначала connect к script-message-received::name, потом register.
	 */
	g_signal_connect(manager, "script-message-received::native", G_CALLBACK(on_native_message), NULL);
	if (!webkit_user_content_manager_register_script_message_handler(manager, "native")) {
		g_warning("не удалось зарегистрировать script message handler native");
	}

	WebKitWebView *view = WEBKIT_WEB_VIEW(webkit_web_view_new_with_user_content_manager(manager));
	WebKitSettings *settings = webkit_web_view_get_settings(view);
	webkit_settings_set_enable_fullscreen(settings, FALSE);
	webkit_settings_set_javascript_can_open_windows_automatically(settings, FALSE);
	/* file:// toast-ui.html должен читать соседние TTF через @font-face. */
	webkit_settings_set_allow_file_access_from_file_urls(settings, TRUE);
	webkit_settings_set_default_font_family(settings, "HeliosCond");
	webkit_settings_set_sans_serif_font_family(settings, "HeliosCond");
#if WEBKIT_CHECK_VERSION(2, 16, 0)
	webkit_settings_set_hardware_acceleration_policy(settings, WEBKIT_HARDWARE_ACCELERATION_POLICY_NEVER);
#endif
	{
		/* Непрозрачный фон карточки: без композитора прозрачные пиксели становятся чёрными. */
		webkit_web_view_set_background_color(view, &k_card_bg);
	}
	g_object_unref(manager);

	g_signal_connect(view, "decide-policy", G_CALLBACK(on_decide_policy), NULL);
	g_signal_connect(view, "load-changed", G_CALLBACK(on_load_changed), NULL);
	g_signal_connect(view, "load-failed", G_CALLBACK(on_load_failed), NULL);
	gtk_container_add(GTK_CONTAINER(window), GTK_WIDGET(view));
	g_signal_connect(window, "destroy", G_CALLBACK(on_host_destroy), NULL);
	g_signal_connect(window, "size-allocate", G_CALLBACK(on_size_allocate), NULL);

	g_host.window = window;
	g_host.view = view;
	g_host.ready = 0;
	g_host.card_count = 0;
	g_host.last_css_w = 0;
	g_host.last_css_h = 0;
	g_host.last_host_w = 0;
	g_host.last_host_h = 0;
	g_host.shrink_id = 0;
	g_host.shrink_tries = 0;
	apply_view_zoom();
	connect_layout_watchers(window);

	/* Короткий map 1×1, чтобы web-process стартовал; после FINISHED спрячем. */
	gtk_widget_set_size_request(window, 1, 1);
	gtk_window_resize(GTK_WINDOW(window), 1, 1);
	gtk_widget_show_all(window);
	host_position_with_size(1, 1);

	char *html_path = find_toast_html_path();
	if (html_path != NULL) {
		char *uri = g_filename_to_uri(html_path, NULL, NULL);
		g_message("toast load_uri: %s", uri != NULL ? uri : html_path);
		if (uri != NULL) {
			webkit_web_view_load_uri(view, uri);
			g_free(uri);
		} else {
			g_warning("не удалось собрать file:// для %s", html_path);
		}
		g_free(html_path);
	} else {
		g_warning("не найден toast-ui.html");
		webkit_web_view_load_html(
			view,
			"<!DOCTYPE html><html><body style=\"background:transparent\">"
			"<script>"
			"window.ogToastAdd=function(){};"
			"window.ogToastSetMaxHeight=function(){};"
			"if(window.webkit&&webkit.messageHandlers.native)"
			"webkit.messageHandlers.native.postMessage('ready');"
			"</script></body></html>",
			"about:blank"
		);
	}
}

/* Размер окна берём из возвращаемого значения JS — поддерживаемый путь evaluate_javascript. */
static void on_inject_js_finished(GObject *object, GAsyncResult *result, gpointer user_data) {
	(void)user_data;
	GError *error = NULL;
	JSCValue *value = webkit_web_view_evaluate_javascript_finish(WEBKIT_WEB_VIEW(object), result, &error);
	if (value == NULL) {
		g_warning("toast inject JS failed: %s", error != NULL ? error->message : "unknown");
		if (error != NULL) {
			g_error_free(error);
		}
		if (g_host.window != NULL && g_host.card_count > 0) {
			gtk_widget_show_all(g_host.window);
			host_position_with_size(scaled_px(g_host.window, k_stack_width), scaled_px(g_host.window, k_min_height));
		}
		return;
	}

	gint height = k_min_height;
	if (jsc_value_is_string(value)) {
		char *str = jsc_value_to_string(value);
		g_message("toast inject JS result: %s", str != NULL ? str : "(null)");
		if (str != NULL && g_strcmp0(str, "noapi") == 0) {
			g_warning("ogToastAdd отсутствует в toast-ui.html");
		} else if (str != NULL) {
			int parsed = atoi(str);
			if (parsed > 1) {
				height = parsed;
			}
		}
		g_free(str);
	} else {
		g_warning("toast inject JS: ожидалась строка с высотой");
	}
	g_object_unref(value);

	if (g_host.window != NULL && g_host.card_count > 0) {
		gtk_widget_show_all(g_host.window);
		/* Высоту берём из последнего resize JS: inject часто меряет карточку ещё в узком окне. */
		if (g_host.last_css_h >= k_min_height && g_host.last_css_h <= max_stack_height_css(g_host.window)) {
			apply_css_size(k_stack_width, g_host.last_css_h);
		} else if (
			height >= k_min_height &&
			height <= max_stack_height_css(g_host.window) &&
			host_width_ready()
		) {
			apply_css_size(k_stack_width, height);
		} else {
			host_position_with_size(
				scaled_px(g_host.window, k_stack_width),
				scaled_px(g_host.window, k_min_height)
			);
			schedule_relayout();
		}
		{
			gint wx = 0;
			gint wy = 0;
			gint ww = 0;
			gint wh = 0;
			gtk_window_get_position(GTK_WINDOW(g_host.window), &wx, &wy);
			gtk_window_get_size(GTK_WINDOW(g_host.window), &ww, &wh);
			g_message("toast shown: pos=%d,%d size=%dx%d (content h=%d)", wx, wy, ww, wh, height);
		}
	}
}

static void inject_toast_now(OgToastRequest *req) {
	if (req == NULL || g_host.view == NULL || g_host.window == NULL) {
		free_request(req);
		return;
	}

	apply_view_zoom();
	/* Сначала дать окну ширину макета: иначе WebKit верстает карточку в 1×1. */
	host_position_with_size(
		scaled_px(g_host.window, k_stack_width),
		g_host.last_css_h >= k_min_height ? round_to_int(g_host.last_css_h * current_zoom()) : scaled_px(g_host.window, k_min_height)
	);
	pump_gtk();

	char idbuf[64];
	g_snprintf(idbuf, sizeof(idbuf), "%p", req->closed_id);

	if (g_host.closed_by_id != NULL) {
		g_hash_table_insert(g_host.closed_by_id, g_strdup(idbuf), req->closed_id);
	}
	g_host.card_count++;

	char *q_id = json_quote(idbuf);
	char *q_title = json_quote(req->title);
	char *q_body = json_quote(req->body);
	char *q_url = json_quote(req->open_url != NULL ? req->open_url : "");
	/*
	 * Возвращаем scrollHeight строкой — evaluate_javascript_finish умеет только
	 * примитивы (документация / практика WebKitGTK).
	 */
	char *script = g_strdup_printf(
		"(function(){"
		"if(typeof window.ogToastAdd!=='function')return 'noapi';"
		"window.ogToastSetMaxHeight(%d);"
		"window.ogToastAdd(%s,%s,%s,%d,%s);"
		"var lw=Math.max(document.documentElement.clientWidth||0,window.innerWidth||0);"
		"if(lw<%d)return '0';"
		"var f=document.querySelector('.toast.is-front');"
		"var h=f?Math.ceil(f.getBoundingClientRect().height):0;"
		"return String(Math.max(1,h||%d));"
		"})()",
		max_stack_height_css(g_host.window),
		q_id,
		q_title,
		q_body,
		req->urgent ? 1 : 0,
		q_url,
		k_stack_width - 8,
		k_min_height
	);
	webkit_web_view_evaluate_javascript(
		g_host.view,
		script,
		-1,
		NULL,
		NULL,
		NULL,
		on_inject_js_finished,
		NULL
	);
	g_free(script);
	g_free(q_id);
	g_free(q_title);
	g_free(q_body);
	g_free(q_url);
	free_request(req);
}

static gboolean pending_watchdog(gpointer data) {
	(void)data;
	if (g_host.ready || g_host.pending == NULL) {
		g_host.pending_watch_id = 0;
		return G_SOURCE_REMOVE;
	}
	g_host.pending_ticks++;
	if (g_host.pending_ticks == 1 || g_host.pending_ticks % 10 == 0) {
		g_warning("ждём готовности toast-ui.html (%d с)...", g_host.pending_ticks / 2);
	}
	if (g_host.pending_ticks > 120) {
		g_warning("toast-ui.html не готов — очередь уведомлений сброшена");
		for (GList *it = g_host.pending; it != NULL; it = it->next) {
			OgToastRequest *req = (OgToastRequest *)it->data;
			ogGoToastClosed(req->closed_id);
			free_request(req);
		}
		g_list_free(g_host.pending);
		g_host.pending = NULL;
		g_host.pending_watch_id = 0;
		return G_SOURCE_REMOVE;
	}
	return G_SOURCE_CONTINUE;
}

static gboolean inject_toast_idle(gpointer data) {
	OgToastRequest *req = (OgToastRequest *)data;
	ensure_host();

	if (g_host.ready) {
		inject_toast_now(req);
		return G_SOURCE_REMOVE;
	}

	g_host.pending = g_list_append(g_host.pending, req);
	if (g_host.pending_watch_id == 0) {
		g_host.pending_ticks = 0;
		g_host.pending_watch_id = g_timeout_add(500, pending_watchdog, NULL);
	}
	return G_SOURCE_REMOVE;
}

int og_toast_init(void) {
	/*
	 * Обход чёрного/пустого WebView (EGL/DMA-BUF). FALSE = не перетирать, если уже задано.
	 * См. известные проблемы WebKitGTK + Mesa/NVIDIA.
	 */
	/*
	 * DMABUF на части Astra/VM даёт пустой кадр. Compositing не отключаем:
	 * без него WebKit заливает углы и поля окна непрозрачным чёрным.
	 */
	g_setenv("WEBKIT_DISABLE_DMABUF_RENDERER", "1", FALSE);

	if (!gtk_init_check(NULL, NULL)) {
		return 1;
	}
	load_helios_fonts();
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
	g_idle_add(inject_toast_idle, req);
}
