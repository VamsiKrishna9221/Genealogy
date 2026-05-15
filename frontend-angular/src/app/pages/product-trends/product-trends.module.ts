import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

import { SharedModule } from '../../shared/shared.module';
import { ProductTrendsComponent } from './product-trends.component';

const routes: Routes = [
  { path: '', component: ProductTrendsComponent },
];

@NgModule({
  declarations: [ProductTrendsComponent],
  imports: [
    SharedModule,
    RouterModule.forChild(routes),
  ],
})
export class ProductTrendsModule {}
