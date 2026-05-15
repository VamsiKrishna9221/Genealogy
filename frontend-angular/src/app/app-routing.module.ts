import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadChildren: () => import('./pages/dashboard/dashboard.module').then(m => m.DashboardModule),
  },
  {
    path: 'tree',
    loadChildren: () => import('./pages/traceability-tree/traceability-tree.module').then(m => m.TraceabilityTreeModule),
  },
  {
    path: 'batch/:batchNo',
    loadChildren: () => import('./pages/batch-detail/batch-detail.module').then(m => m.BatchDetailModule),
  },
  {
    path: 'trends',
    loadChildren: () => import('./pages/product-trends/product-trends.module').then(m => m.ProductTrendsModule),
  },
  {
    path: 'vendor-intelligence',
    loadChildren: () => import('./pages/vendor-intelligence/vendor-intelligence.module').then(m => m.VendorIntelligenceModule),
  },
  { path: '**',     redirectTo: '' }
];

@NgModule({
  imports: [RouterModule.forRoot(routes)],
  exports: [RouterModule]
})
export class AppRoutingModule {}
