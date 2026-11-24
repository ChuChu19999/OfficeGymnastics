import { PayloadsTable } from '@/widgets/PayloadsTable';
import { Layout } from '@/shared/ui/Layout';
import './NotificationsPage.css';

const NotificationsPage = () => {
  return (
    <Layout title="Уведомления">
      <div className="notifications-page">
        <PayloadsTable />
      </div>
    </Layout>
  );
};

export default NotificationsPage;
