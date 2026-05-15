import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

import { SharedModule } from '../../shared/shared.module';
import { BatchDetailComponent } from './batch-detail.component';

const routes: Routes = [
  { path: '', component: BatchDetailComponent },
];

@NgModule({
  declarations: [BatchDetailComponent],
  imports: [
    SharedModule,
    RouterModule.forChild(routes),
  ],
})
export class BatchDetailModule {}
