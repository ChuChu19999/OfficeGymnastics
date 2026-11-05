import { Form, Switch } from 'antd';
import type { Kind } from '@/entities/Kind';
import { Button } from '@/shared/ui/Button';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { Input, InputText } from '@/shared/ui/FormItems';
import { DeleteOutlined, EditOutlined, PlusOutlined } from '@/shared/ui/icons';
import { Modal } from '@/shared/ui/Modal';
import { useEditKindModal } from '../model/useEditKindModal';
import './EditKindModal.css';

interface EditKindModalProps {
  open: boolean;
  kind: Kind | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const ExclusionFields = () => (
  <>
    <Form.Item name="kind_id" hidden>
      <Input />
    </Form.Item>
    <Form.Item name="username" label="Логин пользователя">
      <Input placeholder="ivanov" />
    </Form.Item>
    <Form.Item name="hostname" label="Имя компьютера">
      <Input placeholder="ws-ivanov" />
    </Form.Item>
    <Form.Item name="reason" label="Причина">
      <Input />
    </Form.Item>
    <Form.Item name="is_active" label="Активно" valuePropName="checked">
      <Switch />
    </Form.Item>
  </>
);

const EditKindModal = ({ open, kind, onClose, onSuccess }: EditKindModalProps) => {
  const modal = useEditKindModal({ open, kind, onClose, onSuccess });

  if (!open || !kind) {
    return null;
  }

  return (
    <>
      <Modal
        header="Редактирование вида уведомления"
        onClose={modal.handleClose}
        onCancel={modal.handleClose}
        onSave={() => {
          void modal.handleSubmit();
        }}
        saveButtonText="Сохранить"
        showEditButton={false}
        editable={false}
        modalWidth="450"
      >
        <Form form={modal.form} layout="vertical">
          <Form.Item
            name="name"
            label="Название"
            rules={[{ required: true, message: 'Укажите название' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="description" label="Описание">
            <InputText rows={3} />
          </Form.Item>
          <Form.Item name="is_active" label="Активен" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>

        <div className="edit-kind-exclusions">
          <div className="edit-kind-exclusions-header">
            <span className="edit-kind-exclusions-title">Исключения</span>
            <Button
              type="link"
              size="small"
              icon={<PlusOutlined />}
              onClick={() => modal.setCreateExclusionOpen(true)}
            >
              Добавить
            </Button>
          </div>
          <p className="edit-kind-exclusions-hint">
            Действуют постоянно. Для этого вида или для всех видов. К конкретному уведомлению не
            привязаны.
          </p>
          {modal.exclusions.length === 0 ? (
            <p className="edit-kind-exclusions-empty">Пока нет исключений</p>
          ) : (
            <ul className="edit-kind-exclusions-list">
              {modal.exclusions.map(item => (
                <li key={item.id} className="edit-kind-exclusions-item">
                  <div className="edit-kind-exclusions-main">
                    <span className="edit-kind-exclusions-name">
                      {item.reason || 'Без причины'}
                      {item.kind_id === null ? ' · все виды' : ''}
                      {item.is_active ? '' : ' · выключено'}
                    </span>
                    <span className="edit-kind-exclusions-meta">
                      {[
                        item.username ? `логин ${item.username}` : null,
                        item.hostname ? `ПК ${item.hostname}` : null,
                      ]
                        .filter(Boolean)
                        .join(' · ') || 'любой пользователь / любой ПК'}
                    </span>
                  </div>
                  <div className="edit-kind-exclusions-actions">
                    <Button
                      type="text"
                      size="small"
                      icon={<EditOutlined />}
                      className="edit-kind-exclusions-edit"
                      onClick={() => modal.openEditExclusion(item)}
                    />
                    <Button
                      type="text"
                      size="small"
                      danger
                      icon={<DeleteOutlined />}
                      onClick={() => modal.openDeleteExclusion(item)}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Modal>

      {modal.createExclusionOpen ? (
        <Modal
          header="Добавление исключения"
          onClose={() => modal.setCreateExclusionOpen(false)}
          onCancel={() => modal.setCreateExclusionOpen(false)}
          onSave={() => {
            void modal.handleCreateExclusion();
          }}
          saveButtonText="Добавить"
          showEditButton={false}
          editable={false}
          modalWidth="450"
        >
          <Form form={modal.exclusionForm} layout="vertical">
            <ExclusionFields />
          </Form>
        </Modal>
      ) : null}

      {modal.editExclusionOpen && modal.selectedExclusion ? (
        <Modal
          header="Редактирование исключения"
          onClose={modal.closeEditExclusion}
          onCancel={modal.closeEditExclusion}
          onSave={() => {
            void modal.handleUpdateExclusion();
          }}
          saveButtonText="Сохранить"
          showEditButton={false}
          editable={false}
          modalWidth="450"
        >
          <Form form={modal.exclusionForm} layout="vertical">
            <ExclusionFields />
          </Form>
        </Modal>
      ) : null}

      {modal.deleteExclusionOpen && modal.selectedExclusion ? (
        <ConfirmationModal
          open={modal.deleteExclusionOpen}
          title="Удаление исключения"
          message={`Удалить исключение «${modal.deleteExclusionLabel}»?`}
          confirmText="Подтвердить"
          cancelText="Отмена"
          modalWidth="450"
          onCancel={modal.closeDeleteExclusion}
          onConfirm={() => {
            void modal.handleDeleteExclusion();
          }}
        />
      ) : null}
    </>
  );
};

export default EditKindModal;
