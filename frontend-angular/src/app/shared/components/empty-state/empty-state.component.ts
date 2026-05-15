import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-empty-state',
  templateUrl: './empty-state.component.html',
  styleUrls: ['./empty-state.component.scss'],
})
export class EmptyStateComponent {
  @Input() icon = 'pi pi-circle';
  @Input() title = '';
  @Input() message = 'No records found';
  @Input() tone: 'default' | 'error' = 'default';
  @Input() large = false;
}
