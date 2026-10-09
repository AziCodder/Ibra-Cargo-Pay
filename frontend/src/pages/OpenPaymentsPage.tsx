import { Empty, Spin, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { listOpenPayments } from '../api/openPayments';
import type { OpenPayment } from '../types';
import { fmt } from '../utils/format';

const { Text } = Typography;

const PRIORITY_LABELS: Record<OpenPayment['priority'], { label: string; color: string }> = {
  urgent: { label: 'Срочно', color: 'red' },
  normal: { label: 'Обычная', color: 'default' },
  deferred: { label: 'Отложено', color: 'gold' },
};

/** «Оплаты в работе»: все заявки на оплату, по которым оплачено меньше, чем к оплате. */
export default function OpenPaymentsPage() {
  const navigate = useNavigate();
  const { data, isLoading } = useQuery({
    queryKey: ['open-payments'],
    queryFn: listOpenPayments,
  });

  const columns: ColumnsType<OpenPayment> = [
    {
      title: 'Товар',
      key: 'items',
      render: (_, r) => (
        <div>
          {r.item_names.map((name, i) => (
            <div key={`${r.id}-${i}`}>{name}</div>
          ))}
        </div>
      ),
    },
    {
      title: 'К оплате',
      key: 'total',
      align: 'right',
      render: (_, r) => fmt(r.total_amount, r.currency),
    },
    {
      title: 'Оплачено',
      key: 'paid',
      align: 'right',
      render: (_, r) => fmt(r.paid_amount, r.currency),
    },
    {
      title: 'Остаток',
      key: 'remaining',
      align: 'right',
      render: (_, r) => <Text type="warning">{fmt(r.remaining_amount, r.currency)}</Text>,
    },
    {
      title: 'Приоритет',
      key: 'priority',
      render: (_, r) => (
        <Tag color={PRIORITY_LABELS[r.priority].color}>{PRIORITY_LABELS[r.priority].label}</Tag>
      ),
    },
    {
      title: 'Проект',
      key: 'project',
      render: (_, r) => (
        <a
          href={`/projects/${r.project_id}`}
          onClick={(e) => {
            // Не перезагружаем страницу и не теряем клик по строке
            e.preventDefault();
            e.stopPropagation();
            navigate(`/projects/${r.project_id}`);
          }}
        >
          №{r.project_number} {r.project_name}
        </a>
      ),
    },
  ];

  return (
    <div style={{ padding: 'clamp(16px, 3vw, 24px)' }}>
      <h2 style={{ margin: '0 0 20px', fontSize: 'clamp(18px, 3vw, 22px)' }}>
        Оплаты в работе
      </h2>

      {isLoading ? (
        <div style={{ textAlign: 'center', paddingTop: 64 }}>
          <Spin size="large" />
        </div>
      ) : !data?.items.length ? (
        <Empty description="Незакрытых оплат нет" />
      ) : (
        <Table<OpenPayment>
          rowKey="id"
          columns={columns}
          dataSource={data.items}
          pagination={false}
          scroll={{ x: 'max-content' }}
          onRow={(r) => ({
            onClick: () => navigate(`/projects/${r.project_id}`),
            style: { cursor: 'pointer' },
          })}
        />
      )}
    </div>
  );
}
