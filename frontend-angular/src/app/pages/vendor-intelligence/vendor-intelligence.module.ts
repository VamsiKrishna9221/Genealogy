import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

import { SharedModule } from '../../shared/shared.module';
import { VendorIntelligenceComponent } from './vendor-intelligence.component';

const routes: Routes = [
  { path: '', component: VendorIntelligenceComponent },
];

@NgModule({
  declarations: [VendorIntelligenceComponent],
  imports: [
    SharedModule,
    RouterModule.forChild(routes),
  ],
})
export class VendorIntelligenceModule {}
