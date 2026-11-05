import { Form, Switch } from 'antd';
import { useKinds } from '@/entities/Kind';
import { PayloadImageField } from '@/entities/Payload';
import { ScheduleFormFields } from '@/entities/Schedule';
import { Input, InputText, Select } from '@/shared/ui/FormItems';
import { Modal } from '@/shared/ui/Modal';
import { useCreatePayloadModal } from '../model/useCreatePayloadModal';

interface CreatePayloadModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
  defaultKindId?: string;
}

const CreatePayloadModal = ({
  open,
  onClose,
  onSuccess,
  defaultKindId,
}: CreatePayloadModalProps) => {
  const modal = useCreatePayloadModal({ open, onClose, onSuccess, defaultKindId });
  const { data: kinds = [], isLoading: kindsLoading } = useKinds(open && !defaultKindId);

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
        {defaultKindId ? (
          <Form.Item name="kind_id" hidden>
            <Input />
          </Form.Item>
        ) : (
          <Form.Item
            name="kind_id"
            label="Вид"
            rules={[{ required: true, message: 'Выберите вид' }]}
          >
            <Select
              loading={kindsLoading}
              placeholder="Выберите вид"
              options={kinds.map(kind => ({
                value: kind.id,
                label: `${kind.name} (${kind.code})`,
              }))}
            />
          </Form.Item>
        )}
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
        <Form.Item label="Изображение">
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
