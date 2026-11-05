import { Form, Switch } from 'antd';
import { Input, InputText } from '@/shared/ui/FormItems';
import { Modal } from '@/shared/ui/Modal';
import { useCreateKindModal } from '../model/useCreateKindModal';

interface CreateKindModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

const CreateKindModal = ({ open, onClose, onSuccess }: CreateKindModalProps) => {
  const modal = useCreateKindModal({ open, onClose, onSuccess });

  if (!open) {
    return null;
  }

  return (
    <Modal
      header="Добавление вида уведомления"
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
      <Form form={modal.form} layout="vertical" initialValues={{ is_active: true }}>
        <Form.Item name="code" label="Код" rules={[{ required: true, message: 'Укажите код' }]}>
          <Input placeholder="office_gymnastics" />
        </Form.Item>
        <Form.Item
          name="name"
          label="Название"
          rules={[{ required: true, message: 'Укажите название' }]}
        >
          <Input placeholder="Производственная гимнастика" />
        </Form.Item>
        <Form.Item name="description" label="Описание">
          <InputText rows={3} placeholder="Пояснение для администраторов" />
        </Form.Item>
        <Form.Item name="is_active" label="Активен" valuePropName="checked">
          <Switch />
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default CreateKindModal;
