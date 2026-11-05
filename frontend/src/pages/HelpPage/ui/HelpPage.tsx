import { APP_VERSION } from '@/shared/config';
import { Layout } from '@/shared/ui/Layout';
import './HelpPage.css';

const HelpPage = () => {
  return (
    <Layout title="Помощь">
      <div className="help-page-wrapper">
        <div className="help-page-content">
          <section className="help-guide-section">
            <p className="title">Новости обновлений</p>
            <div>
              <p className="version-title">Версия {APP_VERSION}:</p>
              <ul className="list">
                <li className="list-item">Сервис инициализирован</li>
              </ul>
            </div>
          </section>
        </div>
        <div>
          <p className="title">Если у Вас возникли вопросы по работе в системе:</p>
          <ul className="list">
            <li className="list-item">позвоните по номеру телефона 9-66-99</li>
            <li className="list-item">
              оставьте обращение в <a>системе поддержки пользователей</a>
            </li>
          </ul>
        </div>
      </div>
    </Layout>
  );
};

export default HelpPage;
