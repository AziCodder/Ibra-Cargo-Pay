import { useEffect, useState } from 'react';
import { Form, Input, Modal, Select, message } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { listCategories } from '../../api/categories';
import { createProject, updateProject } from '../../api/projects';
import type { Project, ProjectCreate, ProjectUpdate } from '../../types';

/** Максимум категорий у одного проекта (требование заказчика) */
const MAX_CATEGORIES = 3;

type ProjectFormValues = ProjectCreate & { category_ids?: number[] };

interface Props {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
  project?: Project | null;
}

export default function ProjectFormModal({ open, onClose, onSuccess, project }: Props) {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);

  const { data: categories = [], isLoading: categoriesLoading } = useQuery({
    queryKey: ['categories'],
    queryFn: listCategories,
    enabled: open,
  });

  useEffect(() => {
    if (open && project) {
      form.setFieldsValue({
        name: project.name,
        description: project.description ?? '',
        status: project.status,
        category_ids: project.categories?.map((c) => c.id) ?? [],
      });
    } else if (open) {
      form.resetFields();
      form.setFieldsValue({ status: 'active', category_ids: [] });
    }
  }, [open, project, form]);

  const handleSave = async (values: ProjectFormValues) => {
    setLoading(true);
    try {
      if (project) {
        const upd: ProjectUpdate = {
          name: values.name,
          description: values.description || null,
          status: values.status,
          category_ids: values.category_ids ?? [],
        };
        await updateProject(project.id, upd);
        message.success('Проект обновлён');
      } else {
        await createProject({
          name: values.name,
          description: values.description || null,
          status: values.status ?? 'active',
          category_ids: values.category_ids ?? [],
        });
        message.success('Проект создан');
      }
      onSuccess();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      message.error(e.response?.data?.detail ?? 'Ошибка сохранения');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={open}
      title={project ? 'Редактировать проект' : 'Новый проект'}
      onCancel={onClose}
      onOk={() => form.submit()}
      okText="Сохранить"
      cancelText="Отмена"
      confirmLoading={loading}
      destroyOnClose
    >
      <Form form={form} layout="vertical" onFinish={handleSave}>
        <Form.Item
          name="name"
          label="Название"
          rules={[{ required: true, message: 'Введите название' }]}
        >
          <Input />
        </Form.Item>
        <Form.Item name="description" label="Описание">
          <Input.TextArea rows={2} />
        </Form.Item>
        <Form.Item
          name="category_ids"
          label={`Категории (до ${MAX_CATEGORIES})`}
        >
          <Select
            mode="multiple"
            maxCount={MAX_CATEGORIES}
            allowClear
            loading={categoriesLoading}
            placeholder="Без категории"
            optionFilterProp="label"
            options={categories.map((c) => ({ value: c.id, label: c.name }))}
            notFoundContent="Категорий пока нет. Добавьте их в левом меню"
          />
        </Form.Item>
        <Form.Item name="status" label="Статус" initialValue="active">
          <Select
            options={[
              { value: 'active', label: 'В работе' },
              { value: 'closed', label: 'Закрытый' },
            ]}
          />
        </Form.Item>
      </Form>
    </Modal>
  );
}
