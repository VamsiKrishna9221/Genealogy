import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';
import { DashboardComponent } from './pages/dashboard/dashboard.component';
import { TraceabilityTreeComponent } from './pages/traceability-tree/traceability-tree.component';
import { BatchDetailComponent } from './pages/batch-detail/batch-detail.component';

const routes: Routes = [
  { path: '',       component: DashboardComponent },
  { path: 'tree',   component: TraceabilityTreeComponent },
  { path: 'batch/:batchNo', component: BatchDetailComponent },
  { path: '**',     redirectTo: '' }
];

@NgModule({
  imports: [RouterModule.forRoot(routes)],
  exports: [RouterModule]
})
export class AppRoutingModule {}
