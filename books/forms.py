from django import forms
from .models import Book

class SimpleBookForm(forms.ModelForm):
    total_copies = forms.IntegerField(
        min_value=1, max_value=50, initial=1,
        label='تعداد کل نسخه‌ها',
        help_text='هر نسخه یک آیدی نمبر جداگانه و خودکار می‌گیرد.',
        widget=forms.NumberInput(attrs={
            'class': 'form-control', 'placeholder': '۱', 'min': 1, 'max': 50,
        }),
    )
    available_copies = forms.IntegerField(
        min_value=0, max_value=50, initial=1,
        label='تعداد نسخه‌های آمادهٔ امانت',
        help_text='این تعداد از نسخه‌ها برای امانت دادن در دسترس خواهد بود.',
        widget=forms.NumberInput(attrs={
            'class': 'form-control', 'placeholder': '۱', 'min': 0, 'max': 50,
        }),
    )

    class Meta:
        model = Book
        fields = ['title', 'author', 'shelf_number', 'row']
        
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام کتاب را وارد کنید'}),
            'shelf_number': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'مثلاً 5', 'min': 1, 'max': 100}),
            'row': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'مثلاً 2', 'min': 1, 'max': 50}),
            'author': forms.Select(attrs={'class': 'form-control'}),
        }
        
        labels = {
            'title': 'نام کتاب',
            'author': 'نویسنده',
            'shelf_number': 'شماره قفسه',
            'row': 'شماره ردیف',
        }

    def clean(self):
        cleaned_data = super().clean()
        total = cleaned_data.get('total_copies')
        available = cleaned_data.get('available_copies')
        if total is not None and available is not None and available > total:
            self.add_error(
                'available_copies',
                'تعداد نسخه‌های آمادهٔ امانت نمی‌تواند از تعداد کل بیشتر باشد.',
            )
        return cleaned_data