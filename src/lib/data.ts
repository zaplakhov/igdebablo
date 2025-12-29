export type UnitEconomicsData = {
  id: number;
  productName: string;
  category: string;
  sku: string;
  price: number;
  costPrice: number;
  commission: number;
  logistics: number;
  profit: number;
  roi: number;
};

export const unitEconomicsData: UnitEconomicsData[] = [
  { id: 1, productName: 'Женские джинсы', category: 'Джинсы', sku: 'WJ-1025', price: 3499, costPrice: 1200, commission: 455, logistics: 250, profit: 1594, roi: 133 },
  { id: 2, productName: 'Мужская футболка', category: 'Футболки', sku: 'MT-4589', price: 1299, costPrice: 400, commission: 169, logistics: 150, profit: 580, roi: 145 },
  { id: 3, productName: 'Детский комбинезон', category: 'Комбинезоны', sku: 'CO-7891', price: 2199, costPrice: 850, commission: 286, logistics: 200, profit: 863, roi: 101 },
  { id: 4, productName: 'Кроссовки унисекс', category: 'Обувь', sku: 'SN-3321', price: 4999, costPrice: 2100, commission: 650, logistics: 300, profit: 1949, roi: 93 },
  { id: 5, productName: 'Солнцезащитные очки', category: 'Аксессуары', sku: 'SG-9012', price: 999, costPrice: 250, commission: 130, logistics: 100, profit: 519, roi: 208 },
  { id: 6, productName: 'Рюкзак городской', category: 'Аксессуары', sku: 'BP-5543', price: 2999, costPrice: 1100, commission: 390, logistics: 220, profit: 1289, roi: 117 },
  { id: 7, productName: 'Смарт-часы', category: 'Электроника', sku: 'SW-8876', price: 7999, costPrice: 4500, commission: 1040, logistics: 350, profit: 2109, roi: 47 },
];

export type User = {
  id: string;
  name: string;
  email: string;
  status: 'active' | 'blocked';
  registrationDate: string;
}

export const users: User[] = [
  { id: 'usr_1', name: 'Иван Петров', email: 'ivan.p@example.com', status: 'active', registrationDate: '2023-10-15' },
  { id: 'usr_2', name: 'Елена Сидорова', email: 'elena.s@example.com', status: 'active', registrationDate: '2023-11-01' },
  { id: 'usr_3', name: 'Алексей Иванов', email: 'alex.i@example.com', status: 'blocked', registrationDate: '2023-11-20' },
  { id: 'usr_4', name: 'Ольга Кузнецова', email: 'olga.k@example.com', status: 'active', registrationDate: '2023-12-05' },
];