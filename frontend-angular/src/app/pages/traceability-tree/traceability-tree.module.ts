import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

import { SharedModule } from '../../shared/shared.module';
import { TraceabilityTreeComponent } from './traceability-tree.component';

const routes: Routes = [
  { path: '', component: TraceabilityTreeComponent },
];

@NgModule({
  declarations: [TraceabilityTreeComponent],
  imports: [
    SharedModule,
    RouterModule.forChild(routes),
  ],
})
export class TraceabilityTreeModule {}
