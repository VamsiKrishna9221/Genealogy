import { NgModule } from '@angular/core';
import { ScrollingModule } from '@angular/cdk/scrolling';
import { BrowserModule } from '@angular/platform-browser';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { HttpClientModule } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { CommonModule } from '@angular/common';

import { AppRoutingModule } from './app-routing.module';
import { AppComponent } from './app.component';
import { DashboardComponent } from './pages/dashboard/dashboard.component';
import { TraceabilityTreeComponent } from './pages/traceability-tree/traceability-tree.component';
import { BatchDetailComponent } from './pages/batch-detail/batch-detail.component';
import { ProductTrendsComponent } from './pages/product-trends/product-trends.component';

/* ── PrimeNG modules ── */
import { ButtonModule }       from 'primeng/button';
import { InputTextModule }    from 'primeng/inputtext';
import { SidebarModule }      from 'primeng/sidebar';
import { TableModule }        from 'primeng/table';
import { CardModule }         from 'primeng/card';
import { TagModule }          from 'primeng/tag';
import { ProgressBarModule }  from 'primeng/progressbar';
import { DropdownModule }      from 'primeng/dropdown';
import { AutoCompleteModule } from 'primeng/autocomplete';
import { CalendarModule }     from 'primeng/calendar';
import { ToolbarModule }      from 'primeng/toolbar';
import { ToastModule }        from 'primeng/toast';
import { DividerModule }      from 'primeng/divider';
import { SkeletonModule }     from 'primeng/skeleton';
import { ScrollPanelModule }  from 'primeng/scrollpanel';
import { TooltipModule }      from 'primeng/tooltip';
import { BadgeModule }        from 'primeng/badge';
import { AvatarModule }       from 'primeng/avatar';
import { AccordionModule }    from 'primeng/accordion';
import { TabViewModule }      from 'primeng/tabview';
import { PanelModule }        from 'primeng/panel';
import { ChipModule }         from 'primeng/chip';
import { MessageService }     from 'primeng/api';

@NgModule({
  declarations: [
    AppComponent,
    DashboardComponent,
    TraceabilityTreeComponent,
    BatchDetailComponent,
    ProductTrendsComponent,
  ],
  imports: [
    BrowserModule,
    BrowserAnimationsModule,
    HttpClientModule,
    FormsModule,
    CommonModule,
    AppRoutingModule,
    ButtonModule,
    InputTextModule,
    SidebarModule,
    TableModule,
    CardModule,
    TagModule,
    ProgressBarModule,
    DropdownModule,
    CalendarModule,
    ToolbarModule,
    ToastModule,
    DividerModule,
    SkeletonModule,
    ScrollPanelModule,
    TooltipModule,
    BadgeModule,
    AvatarModule,
    AccordionModule,
    TabViewModule,
    PanelModule,
    ChipModule,
    ScrollingModule,
    AutoCompleteModule,
  ],
  providers: [MessageService],
  bootstrap: [AppComponent]
})
export class AppModule {}
