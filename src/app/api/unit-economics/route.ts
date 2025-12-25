import { NextResponse } from 'next/server';
import { unitEconomicsData } from '@/lib/data';

export async function GET() {
  return NextResponse.json(unitEconomicsData);
}
