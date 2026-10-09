import client from './client';
import type { OpenPaymentList } from '../types';

export async function listOpenPayments(): Promise<OpenPaymentList> {
  const res = await client.get<OpenPaymentList>('/open-payments');
  return res.data;
}
