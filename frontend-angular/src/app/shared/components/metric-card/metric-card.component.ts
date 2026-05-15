import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-metric-card',
  templateUrl: './metric-card.component.html',
  styleUrls: ['./metric-card.component.scss'],
})
export class MetricCardComponent {
  @Input() label = '';
  @Input() value: string | number | null = null;
  @Input() unit = '';
  @Input() icon = '';
  @Input() accent = 'var(--accent)';
}
