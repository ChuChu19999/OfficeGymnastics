import { useEffect, useState } from 'react';
import { Upload } from 'antd';
import { Button } from '@/shared/ui/Button';
import { DeleteOutlined, InboxOutlined } from '@/shared/ui/icons';
import './PayloadImageField.css';

interface PayloadImageFieldProps {
  file: File | null;
  onFileChange: (file: File | null) => void;
  existingImageUrl?: string | null;
  keepExistingImage?: boolean;
  onDetachExisting?: () => void;
}

/** Поле изображения уведомления: предпросмотр текущего, открепление и загрузка нового. */
const PayloadImageField = ({
  file,
  onFileChange,
  existingImageUrl = null,
  keepExistingImage = false,
  onDetachExisting,
}: PayloadImageFieldProps) => {
  const [localPreviewUrl, setLocalPreviewUrl] = useState<string | null>(null);
  const showExisting = Boolean(keepExistingImage && existingImageUrl && !file);
  const previewUrl = file ? localPreviewUrl : showExisting ? existingImageUrl : null;

  useEffect(() => {
    if (!file) {
      setLocalPreviewUrl(null);
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    setLocalPreviewUrl(objectUrl);
    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [file]);

  const handleDetach = () => {
    if (file) {
      onFileChange(null);
      return;
    }
    onDetachExisting?.();
  };

  if (previewUrl) {
    return (
      <div className="payload-image-field">
        <div className="payload-image-field-preview">
          <img src={previewUrl} alt="Изображение уведомления" />
        </div>
        <Button type="default" icon={<DeleteOutlined />} onClick={handleDetach}>
          Открепить
        </Button>
      </div>
    );
  }

  return (
    <div className="payload-image-field">
      <Upload.Dragger
        accept="image/png,image/jpeg,image/webp"
        maxCount={1}
        beforeUpload={selected => {
          onFileChange(selected);
          return false;
        }}
        fileList={[]}
      >
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">Нажмите или перетащите файл PNG, JPEG или WebP</p>
      </Upload.Dragger>
    </div>
  );
};

export default PayloadImageField;
