import client from './client';
import type { Category } from '../types';

export async function listCategories(): Promise<Category[]> {
  const res = await client.get<Category[]>('/categories');
  return res.data;
}

export async function createCategory(name: string): Promise<Category> {
  const res = await client.post<Category>('/categories', { name });
  return res.data;
}

/** Переименование видно сразу у всех проектов с этой категорией. Только админ. */
export async function renameCategory(id: number, name: string): Promise<Category> {
  const res = await client.patch<Category>(`/categories/${id}`, { name });
  return res.data;
}

/** Удаление снимает категорию со всех проектов. Только админ. */
export async function deleteCategory(id: number): Promise<void> {
  await client.delete(`/categories/${id}`);
}

/** Сколько проектов без категорий (вкладка «Без категорий»). */
export async function getUncategorizedCount(): Promise<number> {
  const res = await client.get<{ project_count: number }>('/categories/uncategorized');
  return res.data.project_count;
}
