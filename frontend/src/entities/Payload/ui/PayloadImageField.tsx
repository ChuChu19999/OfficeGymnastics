import { useEffect, useState } from 'react';
import { Upload } from 'antd';
import { Button } from '@/shared/ui/Button';
import { DeleteOutlined, InboxOutlined } from '@/shared/ui/icons';
import './PayloadImageField.css';

const ACCEPT = 'image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp,.html,.htm,text/html';

const isHtmlFile = (file: File | null, contentType?: string | null): boolean => {
  if (file) {
    const type = (file.type || '').toLowerCase();
    const name = file.name.toLowerCase();
    return type.includes('html') || name.endsWith('.html') || name.endsWith('.htm');
  }
  const mime = (contentType || '').toLowerCase();
  return mime.includes('html');
};

interface PayloadImageFieldProps {
  file: File | null;
  onFileChange: (file: File | null) => void;
  existingImageUrl?: string | null;
  existingContentType?: string | null;
  keepExistingImage?: boolean;
  onDetachExisting?: () => void;
}

/** Поле вложения уведомления: изображение или HTML (со встроенными CSS/script). */
const PayloadImageField = ({
  file,
  onFileChange,
  existingImageUrl = null,
  existingContentType = null,
  keepExistingImage = false,
  onDetachExisting,
}: PayloadImageFieldProps) => {
  const [localPreviewUrl, setLocalPreviewUrl] = useState<string | null>(null);
  const showExisting = Boolean(keepExistingImage && existingImageUrl && !file);
  const previewUrl = file ? localPreviewUrl : showExisting ? existingImageUrl : null;
  const htmlMode = isHtmlFile(file, showExisting ? existingContentType : null);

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
          {htmlMode ? (
            <iframe
              className="payload-image-field-frame"
              src={previewUrl}
              title="Предпросмотр HTML"
            />
          ) : (
            <img src={previewUrl} alt="Вложение уведомления" />
          )}
        </div>
        {file ? <p className="payload-image-field-name">{file.name}</p> : null}
        <Button type="default" icon={<DeleteOutlined />} onClick={handleDetach}>
          Открепить
        </Button>
      </div>
    );
  }

  return (
    <div className="payload-image-field">
      <Upload.Dragger
        accept={ACCEPT}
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
        <p className="ant-upload-text">Нажмите или перетащите файл</p>
        <p className="ant-upload-hint">PNG, JPEG, WebP или HTML (CSS и script внутри файла)</p>
      </Upload.Dragger>
    </div>
  );
};

export default PayloadImageField;
