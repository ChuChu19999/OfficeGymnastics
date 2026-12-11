import { Form, Switch } from 'antd';
import { PayloadImageField, type Payload } from '@/entities/Payload';
import { ScheduleFormFields } from '@/entities/Schedule';
import { Button } from '@/shared/ui/Button';
import { ConfirmationModal } from '@/shared/ui/ConfirmationModal';
import { Input, InputText, Select } from '@/shared/ui/FormItems';
import { DeleteOutlined, EditOutlined, PlusOutlined } from '@/shared/ui/icons';
import { Modal } from '@/shared/ui/Modal';
import { useEditPayloadModal } from '../model/useEditPayloadModal';
import ExclusionUsernameField from './ExclusionUsernameField';
import './EditPayloadModal.css';

interface EditPayloadModalProps {
  open: boolean;
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const ExclusionFields = () => (
  <>
    <Form.Item name="payload_id" hidden>
      <Input />
    </Form.Item>
    <ExclusionUsernameField />
    <Form.Item name="reason" label="Причина">
      <Input />
    </Form.Item>
  </>
);

const EditPayloadModal = ({ open, payload, onClose, onSuccess }: EditPayloadModalProps) => {
  const modal = useEditPayloadModal({ open, payload, onClose, onSuccess });
  const exclusionMode = Form.useWatch('exclusion_mode', modal.form) ?? 'exclude';
  const isIncludeOnly = exclusionMode === 'include_only';

  if (!open || !payload) {
    return null;
  }

  return (
    <>
      <Modal
        header="Редактирование уведомления"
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
            name="title"
            label="Заголовок"
            rules={[{ required: true, message: 'Укажите заголовок' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="body"
            label="Текст уведомления"
            rules={[{ required: true, message: 'Укажите текст уведомления' }]}
          >
            <InputText rows={4} />
          </Form.Item>
          <Form.Item label="Вложение">
            <PayloadImageField
              file={modal.imageFile}
              onFileChange={modal.setImageFile}
              existingImageUrl={modal.existingImageUrl}
              existingContentType={modal.existingContentType}
              keepExistingImage={modal.keepExistingImage}
              onDetachExisting={modal.detachExistingImage}
            />
          </Form.Item>
          <Form.Item name="is_active" label="Активно" valuePropName="checked">
            <Switch />
          </Form.Item>
          <ScheduleFormFields />

          <div className="edit-payload-exclusions">
            <div className="edit-payload-exclusions-header">
              <span className="edit-payload-exclusions-title">
                {isIncludeOnly ? 'Получатели' : 'Исключения'}
              </span>
              <Button
                type="link"
                size="small"
                icon={<PlusOutlined />}
                onClick={() => modal.setCreateExclusionOpen(true)}
              >
                Добавить
              </Button>
            </div>
            <Form.Item
              name="exclusion_mode"
              label="Режим исключения"
              className="edit-payload-exclusions-mode"
              tooltip="Исключить указанных — уведомление получат все, кроме людей из списка. Только указанные — уведомление получат только люди из списка."
            >
              <Select
                options={[
                  { value: 'exclude', label: 'Исключить указанных' },
                  { value: 'include_only', label: 'Только указанные' },
                ]}
              />
            </Form.Item>
            {modal.exclusions.length === 0 ? (
              <p className="edit-payload-exclusions-empty">
                {isIncludeOnly
                  ? 'Список пуст — уведомление никому не уйдёт'
                  : 'Пока нет исключений'}
              </p>
            ) : (
              <ul className="edit-payload-exclusions-list">
                {modal.exclusions.map(item => (
                  <li key={item.id} className="edit-payload-exclusions-item">
                    <div className="edit-payload-exclusions-main">
                      <span className="edit-payload-exclusions-name">
                        {item.reason || 'Без причины'}
                      </span>
                      <span className="edit-payload-exclusions-meta">
                        {[
                          item.username ? `логин ${item.username}` : null,
                          item.hostname ? `ПК ${item.hostname}` : null,
                        ]
                          .filter(Boolean)
                          .join(' · ') || 'любой пользователь / любой ПК'}
                      </span>
                    </div>
                    <div className="edit-payload-exclusions-actions">
                      <Button
                        type="text"
                        size="small"
                        icon={<EditOutlined />}
                        aria-label={
                          isIncludeOnly ? 'Редактировать получателя' : 'Редактировать исключение'
                        }
                        className="edit-payload-exclusions-edit"
                        onClick={() => modal.openEditExclusion(item)}
                      />
                      <Button
                        type="text"
                        size="small"
                        danger
                        icon={<DeleteOutlined />}
                        aria-label={isIncludeOnly ? 'Удалить получателя' : 'Удалить исключение'}
                        onClick={() => modal.openDeleteExclusion(item)}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Form>
      </Modal>

      {modal.createExclusionOpen ? (
        <Modal
          header={isIncludeOnly ? 'Добавление получателя' : 'Добавление исключения'}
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
            <ExclusionFields key={`create-${payload.id}`} />
          </Form>
        </Modal>
      ) : null}

      {modal.editExclusionOpen && modal.selectedExclusion ? (
        <Modal
          header={isIncludeOnly ? 'Редактирование получателя' : 'Редактирование исключения'}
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
            <ExclusionFields key={`edit-${modal.selectedExclusion.id}`} />
          </Form>
        </Modal>
      ) : null}

      {modal.deleteExclusionOpen && modal.selectedExclusion ? (
        <ConfirmationModal
          open={modal.deleteExclusionOpen}
          title={isIncludeOnly ? 'Удаление получателя' : 'Удаление исключения'}
          message={
            isIncludeOnly
              ? `Удалить получателя «${modal.deleteExclusionLabel}»?`
              : `Удалить исключение «${modal.deleteExclusionLabel}»?`
          }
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

export default EditPayloadModal;
