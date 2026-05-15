import { Component, EventEmitter, Input, Output } from '@angular/core';

@Component({
  selector: 'app-page-topbar',
  templateUrl: './page-topbar.component.html',
  styleUrls: ['./page-topbar.component.scss'],
})
export class PageTopbarComponent {
  @Input() title = '';
  @Input() moduleLabel = '';
  @Input() logoSrc = 'assets/caliber-logo.webp';
  @Input() logoAlt = 'Caliber';
  @Input() showLogo = true;
  @Input() showBack = false;
  @Input() statusLabel = '';
  @Input() clock = '';
  @Input() userLabel = '';
  @Input() rightText = '';

  @Output() back = new EventEmitter<void>();
}
