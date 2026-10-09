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
