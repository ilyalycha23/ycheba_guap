export type Row = Record<string, unknown>;
export type Role = 'passenger' | 'dispatcher' | 'cashier' | 'controller' | 'catalog' | 'station' | 'repair' | 'inventory' | 'superuser';
export const roleNames: Record<Role, string> = {
  passenger: 'Пассажир', dispatcher: 'Диспетчер расписания', cashier: 'Кассир', controller: 'Контролёр',
  catalog: 'Администратор справочников', station: 'Дежурный по станции', repair: 'Инженер по ремонту',
  inventory: 'Инженер по инвентаризации', superuser: 'Суперпользователь',
};
export interface Bootstrap { stations: Row[]; trips: Row[]; roles: (Role | { slug: Role; name?: string; label?: string })[]; user: Row | null }
export interface RailwayState {
  stations: Row[]; routes: Row[]; trips: Row[]; seats: Row[]; bookings: Row[]; shifts: Row[];
  service_days: Row[]; repairs: Row[]; inventories: Row[]; assets: Row[]; schemes: Row[];
  summary: Row | Row[]; audit: Row[];
}
export const emptyState: RailwayState = {
  stations: [], routes: [], trips: [], seats: [], bookings: [], shifts: [], service_days: [],
  repairs: [], inventories: [], assets: [], schemes: [], summary: {}, audit: [],
};
export type ActionRunner = (action: string, payload: Row) => Promise<Row | undefined>;
