//go:build linux && cgo

#include "gtk_toast.h"

#include <fontconfig/fontconfig.h>
#include <gtk/gtk.h>
#include <stdlib.h>
#include <string.h>
#include <webkit2/webkit2.h>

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
} g_host;

static const gint k_margin_x = 20;
static const gint k_margin_y = 64;
static const gint k_margin_top = 48;
static const gint k_stack_width = 360;
static const gint k_min_height = 48;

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
	const gint by_margin = geo.height - k_margin_y - k_margin_top;
	const gint by_ratio = (gint)(geo.height * 0.55);
	gint max_h = by_margin < by_ratio ? by_margin : by_ratio;
	if (max_h < 160) {
		max_h = 160;
	}
	return max_h;
}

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
	if (height < 1) {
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
	/* На Wayland resize/move часто игнорятся — size_request на окно и WebView обязателен. */
	if (g_host.view != NULL) {
		gtk_widget_set_size_request(GTK_WIDGET(g_host.view), width, height);
	}
	gtk_widget_set_size_request(g_host.window, width, height);
	gtk_window_set_default_size(GTK_WINDOW(g_host.window), width, height);
	gtk_window_resize(GTK_WINDOW(g_host.window), width, height);
	gtk_window_move(GTK_WINDOW(g_host.window), x, y);
	gtk_window_present(GTK_WINDOW(g_host.window));
}

static void host_hide_if_empty(void) {
	if (g_host.window == NULL || g_host.card_count > 0) {
		return;
	}
	gtk_widget_hide(g_host.window);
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
			if (g_host.window != NULL && g_host.card_count > 0 && height >= k_min_height) {
				gtk_widget_show_all(g_host.window);
				host_position_with_size(width, height);
			}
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
	gtk_window_set_resizable(GTK_WINDOW(window), FALSE);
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
#if WEBKIT_CHECK_VERSION(2, 16, 0)
	webkit_settings_set_hardware_acceleration_policy(settings, WEBKIT_HARDWARE_ACCELERATION_POLICY_NEVER);
#endif
	{
		GdkRGBA transparent = {0.0, 0.0, 0.0, 0.0};
		webkit_web_view_set_background_color(view, &transparent);
	}
	g_object_unref(manager);

	g_signal_connect(view, "decide-policy", G_CALLBACK(on_decide_policy), NULL);
	g_signal_connect(view, "load-changed", G_CALLBACK(on_load_changed), NULL);
	g_signal_connect(view, "load-failed", G_CALLBACK(on_load_failed), NULL);
	gtk_container_add(GTK_CONTAINER(window), GTK_WIDGET(view));
	g_signal_connect(window, "destroy", G_CALLBACK(on_host_destroy), NULL);

	g_host.window = window;
	g_host.view = view;
	g_host.ready = 0;
	g_host.card_count = 0;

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
			host_position_with_size(k_stack_width, k_min_height);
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
		host_position_with_size(k_stack_width, height);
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
		"var b=document.querySelector('.deck-bundle');"
		"var h=b?Math.ceil(b.getBoundingClientRect().height):0;"
		"return String(Math.max(1,h||%d));"
		"})()",
		max_stack_height(g_host.window),
		q_id,
		q_title,
		q_body,
		req->urgent ? 1 : 0,
		q_url,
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
	g_setenv("WEBKIT_DISABLE_COMPOSITING_MODE", "1", FALSE);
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
