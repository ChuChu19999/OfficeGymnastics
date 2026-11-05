import { Upload } from 'antd';
import { InboxOutlined } from '@/shared/ui/icons';
import { Modal } from '@/shared/ui/Modal';
import { useUploadPayloadImageModal } from '../model/useUploadPayloadImageModal';

interface UploadPayloadImageModalProps {
  open: boolean;
  payloadId: string | null;
  onClose: () => void;
  onSuccess?: () => void;
}

const UploadPayloadImageModal = ({
  open,
  payloadId,
  onClose,
  onSuccess,
}: UploadPayloadImageModalProps) => {
  const modal = useUploadPayloadImageModal({ open, payloadId, onClose, onSuccess });

  if (!open) {
    return null;
  }

  return (
    <Modal
      header="Загрузка изображения"
      onClose={modal.handleClose}
      onCancel={modal.handleClose}
      onSave={() => {
        void modal.handleSubmit();
      }}
      saveButtonText="Загрузить"
      showEditButton={false}
      editable={false}
      modalWidth="450"
    >
      <Upload.Dragger
        accept="image/png,image/jpeg,image/webp"
        maxCount={1}
        beforeUpload={file => {
          modal.setFile(file);
          return false;
        }}
        onRemove={() => {
          modal.setFile(null);
        }}
        fileList={
          modal.file
            ? [
                {
                  uid: '-1',
                  name: modal.file.name,
                  status: 'done',
                },
              ]
            : []
        }
      >
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">Нажмите или перетащите файл PNG, JPEG или WebP</p>
      </Upload.Dragger>
    </Modal>
  );
};

export default UploadPayloadImageModal;
