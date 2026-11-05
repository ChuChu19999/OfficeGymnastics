import { PayloadsPanel } from '@/widgets/PayloadsPanel';
import { CreateKindModal } from '@/features/CreateKindModal';
import { DeleteKindModal } from '@/features/DeleteKindModal';
import { EditKindModal } from '@/features/EditKindModal';
import { toDisplayString } from '@/shared/lib/formatting';
import { Button } from '@/shared/ui/Button';
import { DeleteOutlined, EditOutlined, PlusOutlined } from '@/shared/ui/icons';
import { Layout } from '@/shared/ui/Layout';
import { LoadingCard } from '@/shared/ui/LoadingCard';
import { TableEmptyState } from '@/shared/ui/TableEmptyState';
import { useNotificationsPage } from '../model/useNotificationsPage';
import './NotificationsPage.css';

const NotificationsPage = () => {
  const page = useNotificationsPage();

  return (
    <Layout title="Уведомления">
      <div className="notifications-page">
        <aside className="notifications-page-kinds">
          <div className="notifications-page-kinds-header">
            <span className="notifications-page-kinds-title">Виды уведомлений</span>
            <Button
              type="primary"
              size="small"
              icon={<PlusOutlined />}
              onClick={() => page.setCreateOpen(true)}
            >
              Добавить
            </Button>
          </div>

          <LoadingCard loading={page.isLoading} />

          {!page.isLoading && page.kinds.length === 0 ? (
            <TableEmptyState
              title="Нет видов"
              description="Сначала добавьте вид уведомления."
              action={
                <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={() => page.setCreateOpen(true)}
                >
                  Добавить вид
                </Button>
              }
            />
          ) : null}

          {!page.isLoading && page.kinds.length > 0 ? (
            <ul className="notifications-page-kinds-list">
              {page.kinds.map(kind => {
                const selected = kind.id === page.selectedKindId;
                return (
                  <li key={kind.id}>
                    <div
                      className={`notifications-page-kind-item${selected ? ' is-selected' : ''}`}
                      onClick={() => page.setSelectedKindId(kind.id)}
                      onKeyDown={event => {
                        if (event.key === 'Enter' || event.key === ' ') {
                          event.preventDefault();
                          page.setSelectedKindId(kind.id);
                        }
                      }}
                      role="button"
                      tabIndex={0}
                    >
                      <div className="notifications-page-kind-main">
                        <span className="notifications-page-kind-name">{kind.name}</span>
                        <span className="notifications-page-kind-meta">
                          {kind.code}
                          {kind.description ? ` · ${toDisplayString(kind.description)}` : ''}
                          {kind.is_active ? '' : ' · выключен'}
                        </span>
                      </div>
                      <div className="notifications-page-kind-actions">
                        <Button
                          type="text"
                          size="small"
                          icon={<EditOutlined />}
                          className="notifications-page-kind-edit"
                          onClick={event => {
                            event.stopPropagation();
                            page.openEdit(kind);
                          }}
                        />
                        <Button
                          type="text"
                          size="small"
                          danger
                          icon={<DeleteOutlined />}
                          onClick={event => {
                            event.stopPropagation();
                            page.openDelete(kind);
                          }}
                        />
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : null}
        </aside>

        <section className="notifications-page-main">
          {!page.selectedKindId || !page.selectedKind ? (
            <div className="notifications-page-empty">
              <TableEmptyState
                title="Выберите вид"
                description="После выбора вида здесь появятся уведомления."
              />
            </div>
          ) : (
            <>
              <div className="notifications-page-main-header">
                <span className="notifications-page-main-title">{page.selectedKind.name}</span>
              </div>

              <div className="notifications-page-sections">
                <PayloadsPanel
                  kindId={page.selectedKindId}
                  kindCode={page.selectedKind.code}
                  embedded
                />
              </div>
            </>
          )}
        </section>
      </div>

      {page.createOpen ? (
        <CreateKindModal open={page.createOpen} onClose={() => page.setCreateOpen(false)} />
      ) : null}

      {page.editOpen && page.selectedKindForModal ? (
        <EditKindModal
          open={page.editOpen}
          kind={page.selectedKindForModal}
          onClose={page.closeEdit}
        />
      ) : null}

      {page.deleteOpen && page.selectedKindForModal ? (
        <DeleteKindModal
          open={page.deleteOpen}
          kind={page.selectedKindForModal}
          onClose={page.closeDelete}
        />
      ) : null}
    </Layout>
  );
};

export default NotificationsPage;
