import { Form, Switch } from 'antd';
import { PayloadImageField, type Payload } from '@/entities/Payload';
import { ScheduleFormFields } from '@/entities/Schedule';
import { Input, InputText } from '@/shared/ui/FormItems';
import { Modal } from '@/shared/ui/Modal';
import { useEditPayloadModal } from '../model/useEditPayloadModal';

interface EditPayloadModalProps {
  open: boolean;
  payload: Payload | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const EditPayloadModal = ({ open, payload, onClose, onSuccess }: EditPayloadModalProps) => {
  const modal = useEditPayloadModal({ open, payload, onClose, onSuccess });

  if (!open || !payload) {
    return null;
  }

  return (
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
      </Form>
    </Modal>
  );
};

export default EditPayloadModal;
