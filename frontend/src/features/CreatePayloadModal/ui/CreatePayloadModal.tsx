import { Form, Switch } from 'antd';
import { PayloadImageField } from '@/entities/Payload';
import { ScheduleFormFields } from '@/entities/Schedule';
import { Input, InputText } from '@/shared/ui/FormItems';
import { Modal } from '@/shared/ui/Modal';
import { useCreatePayloadModal } from '../model/useCreatePayloadModal';

interface CreatePayloadModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

const CreatePayloadModal = ({ open, onClose, onSuccess }: CreatePayloadModalProps) => {
  const modal = useCreatePayloadModal({ open, onClose, onSuccess });

  if (!open) {
    return null;
  }

  return (
    <Modal
      header="Добавление уведомления"
      onClose={modal.handleClose}
      onCancel={modal.handleClose}
      onSave={() => {
        void modal.handleSubmit();
      }}
      saveButtonText="Добавить"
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
          <PayloadImageField file={modal.imageFile} onFileChange={modal.setImageFile} />
        </Form.Item>
        <Form.Item name="is_active" label="Активно" valuePropName="checked">
          <Switch />
        </Form.Item>
        <ScheduleFormFields />
      </Form>
    </Modal>
  );
};

export default CreatePayloadModal;
