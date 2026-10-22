import { useState } from 'react';
import { Button, Form, Input, Modal, Popconfirm, message } from 'antd';
import { DeleteOutlined } from '@ant-design/icons';
import { useQueryClient } from '@tanstack/react-query';
import { deleteCategory, renameCategory } from '../../api/categories';
import type { Category } from '../../types';

interface Props {
  /** Редактируемая категория; null — модалка закрыта */
  category: Category | null;
  onClose: () => void;
  onDeleted?: (category: Category) => void;
}

function errorDetail(err: unknown, fallback: string): string {
  const e = err as { response?: { data?: { detail?: unknown } } };
  const detail = e.response?.data?.detail;
  return typeof detail === 'string' ? detail : fallback;
}

/** Переименование и удаление категории (только админ). Изменения видны у всех проектов. */
export default function EditCategoryModal({ category, onClose, onDeleted }: Props) {
  const [form] = Form.useForm<{ name: string }>();
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const queryClient = useQueryClient();

  // Название категории показывается на карточках и в карточке проекта — обновляем всё
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ['categories'] }),
      queryClient.invalidateQueries({ queryKey: ['projects'] }),
      queryClient.invalidateQueries({ queryKey: ['project'] }),
    ]);

  const handleSave = async ({ name }: { name: string }) => {
    if (!category) return;
    if (name.trim() === category.name) {
      onClose();
      return;
    }
    setSaving(true);
    try {
      await renameCategory(category.id, name);
      await refresh();
      message.success('Категория переименована');
      onClose();
    } catch (err: unknown) {
      message.error(errorDetail(err, 'Не удалось переименовать категорию'));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!category) return;
    setDeleting(true);
    try {
      await deleteCategory(category.id);
      await refresh();
      message.success('Категория удалена');
      onDeleted?.(category);
      onClose();
    } catch (err: unknown) {
      message.error(errorDetail(err, 'Не удалось удалить категорию'));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <Modal
      open={category !== null}
      title="Редактировать категорию"
      onCancel={onClose}
      destroyOnClose
      footer={
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
          <Popconfirm
            title={`Удалить категорию «${category?.name ?? ''}»?`}
            description={
              <div style={{ maxWidth: 260 }}>
                Проектов с этой категорией: {category?.project_count ?? 0}. Она исчезнет у
                всех, сами проекты останутся. Отменить нельзя.
              </div>
            }
            okText="Удалить"
            cancelText="Отмена"
            okButtonProps={{ danger: true, loading: deleting }}
            onConfirm={handleDelete}
          >
            <Button danger icon={<DeleteOutlined />} disabled={saving}>
              Удалить
            </Button>
          </Popconfirm>
          <div style={{ display: 'flex', gap: 8 }}>
            <Button onClick={onClose}>Отмена</Button>
            <Button
              type="primary"
              loading={saving}
              disabled={deleting}
              onClick={() => form.submit()}
            >
              Сохранить
            </Button>
          </div>
        </div>
      }
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{ name: category?.name }}
        onFinish={handleSave}
      >
        {/* preserve={false}: иначе форма помнит имя прошлой категории и перебивает initialValues */}
        <Form.Item
          name="name"
          label="Название"
          preserve={false}
          rules={[
            { required: true, whitespace: true, message: 'Введите название' },
            { max: 100, message: 'Не длиннее 100 символов' },
          ]}
          extra="Новое название сразу изменится у всех проектов с этой категорией"
        >
          <Input autoFocus maxLength={100} />
        </Form.Item>
      </Form>
    </Modal>
  );
}
