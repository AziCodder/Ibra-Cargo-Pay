import { useState } from 'react';
import { Form, Input, Modal, message } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { createCategory } from '../../api/categories';
import type { Category } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated?: (category: Category) => void;
}

/** Форма добавления категории: одно поле — название. */
export default function AddCategoryModal({ open, onClose, onCreated }: Props) {
  const [form] = Form.useForm<{ name: string }>();
  const [loading, setLoading] = useState(false);
  const queryClient = useQueryClient();

  const handleSave = async ({ name }: { name: string }) => {
    setLoading(true);
    try {
      const category = await createCategory(name);
      await queryClient.invalidateQueries({ queryKey: ['categories'] });
      message.success('Категория добавлена');
      form.resetFields();
      onCreated?.(category);
      onClose();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: unknown } } };
      const detail = e.response?.data?.detail;
      message.error(typeof detail === 'string' ? detail : 'Не удалось добавить категорию');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Новая категория"
      onCancel={onClose}
      onOk={() => form.submit()}
      okText="Добавить"
      cancelText="Отмена"
      confirmLoading={loading}
      destroyOnClose
    >
      <Form form={form} layout="vertical" onFinish={handleSave}>
        <Form.Item
          name="name"
          label="Название"
          rules={[
            { required: true, whitespace: true, message: 'Введите название' },
            { max: 100, message: 'Не длиннее 100 символов' },
          ]}
        >
          <Input autoFocus maxLength={100} />
        </Form.Item>
      </Form>
    </Modal>
  );
}
