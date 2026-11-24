#ifndef OFFICE_NOTIFICATIONS_GTK_TOAST_H
#define OFFICE_NOTIFICATIONS_GTK_TOAST_H

#ifdef __cplusplus
extern "C" {
#endif

/* Реализуется на стороне Go (//export). */
void ogGoToastClosed(void *id);

int og_toast_init(void);
void og_toast_main(void);
void og_toast_quit(void);

/* Показ через WebKitGTK + toast-ui.html. Картинку не качает. open_url может быть NULL. */
void og_toast_show(
	const char *title,
	const char *body,
	const char *open_url,
	int urgent,
	void *closed_id
);

#ifdef __cplusplus
}
#endif

#endif
