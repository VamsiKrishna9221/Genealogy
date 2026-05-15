import { Component, EventEmitter, Input, Output } from '@angular/core';
import { DashboardTypeCard } from '../../dashboard.types';

@Component({
  selector: 'app-dashboard-type-card',
  templateUrl: './dashboard-type-card.component.html',
  styleUrls: ['./dashboard-type-card.component.scss'],
})
export class DashboardTypeCardComponent {
  @Input({ required: true }) card!: DashboardTypeCard;
  @Input() active = false;

  @Output() selected = new EventEmitter<DashboardTypeCard>();

  get unit(): string {
    return this.card.paramName === 'RM' || this.card.paramName === 'PM' ? 'materials' : 'products';
  }
}
