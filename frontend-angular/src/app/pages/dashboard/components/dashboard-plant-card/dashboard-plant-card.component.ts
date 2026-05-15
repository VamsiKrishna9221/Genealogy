import { Component, EventEmitter, Input, Output } from '@angular/core';
import { Plant } from '../../../../core/models/batch.model';

@Component({
  selector: 'app-dashboard-plant-card',
  templateUrl: './dashboard-plant-card.component.html',
  styleUrls: ['./dashboard-plant-card.component.scss'],
})
export class DashboardPlantCardComponent {
  @Input({ required: true }) plant!: Plant;
  @Input() active = false;
  @Input() color = 'var(--accent)';
  @Input() background = 'var(--accent-dim)';

  @Output() selected = new EventEmitter<Plant>();
}
