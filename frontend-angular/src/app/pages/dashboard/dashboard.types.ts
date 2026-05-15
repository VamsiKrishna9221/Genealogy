export interface DashboardModuleCard {
  id: string;
  icon: string;
  title: string;
  description: string;
  countLabel: string;
  colorClass: string;
}

export interface DashboardTypeCard {
  id: string;
  label: string;
  fullLabel: string;
  paramName: string;
  icon: string;
  color: string;
  bgColor: string;
  count: number;
}
