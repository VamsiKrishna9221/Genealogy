import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ScrollingModule } from '@angular/cdk/scrolling';

import { AccordionModule } from 'primeng/accordion';
import { AutoCompleteModule } from 'primeng/autocomplete';
import { AvatarModule } from 'primeng/avatar';
import { BadgeModule } from 'primeng/badge';
import { ButtonModule } from 'primeng/button';
import { CalendarModule } from 'primeng/calendar';
import { CardModule } from 'primeng/card';
import { ChipModule } from 'primeng/chip';
import { DividerModule } from 'primeng/divider';
import { DropdownModule } from 'primeng/dropdown';
import { InputTextModule } from 'primeng/inputtext';
import { PanelModule } from 'primeng/panel';
import { ProgressBarModule } from 'primeng/progressbar';
import { ScrollPanelModule } from 'primeng/scrollpanel';
import { SidebarModule } from 'primeng/sidebar';
import { SkeletonModule } from 'primeng/skeleton';
import { TableModule } from 'primeng/table';
import { TabViewModule } from 'primeng/tabview';
import { TagModule } from 'primeng/tag';
import { ToastModule } from 'primeng/toast';
import { ToolbarModule } from 'primeng/toolbar';
import { TooltipModule } from 'primeng/tooltip';

import { EmptyStateComponent } from './components/empty-state/empty-state.component';
import { LoadingStateComponent } from './components/loading-state/loading-state.component';
import { MetricCardComponent } from './components/metric-card/metric-card.component';
import { PageTopbarComponent } from './components/page-topbar/page-topbar.component';

const SHARED_MODULES = [
  CommonModule,
  FormsModule,
  ScrollingModule,
  AccordionModule,
  AutoCompleteModule,
  AvatarModule,
  BadgeModule,
  ButtonModule,
  CalendarModule,
  CardModule,
  ChipModule,
  DividerModule,
  DropdownModule,
  InputTextModule,
  PanelModule,
  ProgressBarModule,
  ScrollPanelModule,
  SidebarModule,
  SkeletonModule,
  TableModule,
  TabViewModule,
  TagModule,
  ToastModule,
  ToolbarModule,
  TooltipModule,
];

const SHARED_COMPONENTS = [
  EmptyStateComponent,
  LoadingStateComponent,
  MetricCardComponent,
  PageTopbarComponent,
];

@NgModule({
  declarations: SHARED_COMPONENTS,
  imports: SHARED_MODULES,
  exports: [
    ...SHARED_MODULES,
    ...SHARED_COMPONENTS,
  ],
})
export class SharedModule {}
