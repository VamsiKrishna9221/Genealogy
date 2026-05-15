import { Component, EventEmitter, Input, Output } from '@angular/core';
import { DashboardModuleCard } from '../../dashboard.types';

@Component({
  selector: 'app-dashboard-module-card',
  templateUrl: './dashboard-module-card.component.html',
  styleUrls: ['./dashboard-module-card.component.scss'],
})
export class DashboardModuleCardComponent {
  @Input({ required: true }) card!: DashboardModuleCard;
  @Input() active = false;
  @Input() productCount = 0;

  @Output() selected = new EventEmitter<string>();

  get arrow(): string {
    return this.card.id === 'products' ? '→' : '↗';
  }
}
