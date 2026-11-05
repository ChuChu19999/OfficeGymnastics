import { Link } from 'react-router-dom';
import { Result } from 'antd';
import { Button } from '@/shared/ui/Button';
import { Layout } from '@/shared/ui/Layout';

const NotFoundPage = () => (
  <Layout title="Страница не найдена">
    <Result
      status="404"
      title="404"
      subTitle="Такой страницы нет"
      extra={
        <Link to="/">
          <Button type="primary">На главную</Button>
        </Link>
      }
    />
  </Layout>
);

export default NotFoundPage;
