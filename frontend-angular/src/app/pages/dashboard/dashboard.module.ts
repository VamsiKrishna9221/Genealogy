import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';

import { SharedModule } from '../../shared/shared.module';
import { DashboardModuleCardComponent } from './components/dashboard-module-card/dashboard-module-card.component';
import { DashboardPlantCardComponent } from './components/dashboard-plant-card/dashboard-plant-card.component';
import { DashboardTypeCardComponent } from './components/dashboard-type-card/dashboard-type-card.component';
import { DashboardComponent } from './dashboard.component';

const routes: Routes = [
  { path: '', component: DashboardComponent },
];

@NgModule({
  declarations: [
    DashboardComponent,
    DashboardModuleCardComponent,
    DashboardPlantCardComponent,
    DashboardTypeCardComponent,
  ],
  imports: [
    SharedModule,
    RouterModule.forChild(routes),
  ],
})
export class DashboardModule {}
