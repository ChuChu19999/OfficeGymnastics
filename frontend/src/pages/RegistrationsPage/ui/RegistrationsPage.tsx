import { RegistrationsTable } from '@/widgets/RegistrationsTable';
import { Layout } from '@/shared/ui/Layout';
import './RegistrationsPage.css';

const RegistrationsPage = () => (
  <Layout title="Пользователи">
    <div className="registrations-page">
      <RegistrationsTable />
    </div>
  </Layout>
);

export default RegistrationsPage;
